import streamlit as st
import numpy as np
import pandas as pd

SORTAMENT = {
    "Канат одинарной свивки Ø10 мм (ГОСТ 3062-80)": {"A_cm2": 0.588, "E": 1.3e8, "q": 0.0049},
    "Канат одинарной свивки Ø15 мм (ГОСТ 3063-80)": {"A_cm2": 1.320, "E": 1.3e8, "q": 0.0110},
    "Канат двойной свивки Ø20 мм (ГОСТ 7668-80)": {"A_cm2": 1.850, "E": 1.1e8, "q": 0.0155},
    "Канат двойной свивки Ø28 мм (ГОСТ 7668-80)": {"A_cm2": 3.620, "E": 1.1e8, "q": 0.0305},
    "Круг стальной Ø16 мм С245 (ГОСТ 2590-2006)": {"A_cm2": 2.011, "E": 2.06e8, "q": 0.0155},
    "Круг стальной Ø20 мм С245 (ГОСТ 2590-2006)": {"A_cm2": 3.142, "E": 2.06e8, "q": 0.0242},
    "Круг стальной Ø25 мм С345 (ГОСТ 2590-2006)": {"A_cm2": 4.909, "E": 2.06e8, "q": 0.0378},
}

def generate_single_cable(p_start, p_end, sag_f0, n_seg):
    """Генерация узлов и элементов одиночной нити с начальной параболической стрелкой провеса f0."""
    n = int(n_seg)
    t = np.linspace(0.0, 1.0, n + 1)
    coords = np.outer(1.0 - t, p_start) + np.outer(t, p_end)
    # Параболический начальный провес вниз по оси Z: 4 * f0 * t * (1 - t)
    coords[:, 2] -= 4.0 * float(sag_f0) * t * (1.0 - t)

    elements = [(k, k + 1) for k in range(n)]
    supports = [0, n]
    mid_node = n // 2
    return coords, elements, supports, mid_node

@st.cache_data(show_spinner=False)
def run_solver(coords0, elements, df_nodes, EF, q_z, extra_node_idx, extra_Pz, geom_nl, steps, adaptive):
    """Решатель одиночной геометрически нелинейной нити (КЭ 310 ЛИРА-САПР)."""
    n_nodes = len(coords0)
    ndof = 3 * n_nodes
    fixed = []
    for idx, r in df_nodes.iterrows():
        if r["X"]:
            fixed.append(3 * idx)
        if r["Y"]:
            fixed.append(3 * idx + 1)
        if r["Z"]:
            fixed.append(3 * idx + 2)
    free = np.setdiff1d(np.arange(ndof), fixed)
    if len(free) == 0:
        return coords0, np.zeros_like(coords0), pd.DataFrame(), np.zeros((n_nodes, 3)), ["Все узлы закреплены."]

    L0_list = [float(np.linalg.norm(coords0[j] - coords0[i])) for i, j in elements]
    F_tot = np.zeros(ndof)
    for idx, r in df_nodes.iterrows():
        F_tot[3 * idx + 2] += float(r["Pz (кН)"])
    if 0 <= extra_node_idx < n_nodes:
        F_tot[3 * extra_node_idx + 2] += float(extra_Pz)

    for idx, (i, j) in enumerate(elements):
        fn = 0.5 * float(q_z) * L0_list[idx]
        F_tot[3 * i + 2] += fn
        F_tot[3 * j + 2] += fn

    def assemble(u_vec, N_pre=0.0):
        coords = coords0 + u_vec.reshape((n_nodes, 3)) if geom_nl else coords0
        K_tan = np.zeros((ndof, ndof))
        F_int = np.zeros(ndof)
        res = []
        I3 = np.eye(3)

        for idx, (i, j) in enumerate(elements):
            L0 = L0_list[idx]
            vec0 = coords0[j] - coords0[i]
            e0 = vec0 / L0

            if geom_nl:
                vec = coords[j] - coords[i]
                L = float(np.linalg.norm(vec))
                e = vec / L
                eps = (L - L0) / L0
                N_raw = N_pre + EF * eps
                if N_raw <= 0.0:
                    N = 0.0
                    f_el = np.zeros(3)
                    kb = 1e-6 * I3
                    st_txt = "Выключен (N=0)"
                else:
                    N = N_raw
                    f_el = N * e
                    eeT = np.outer(e, e)
                    kb = (EF / L0) * eeT + (N / L) * (I3 - eeT)
                    st_txt = "Растяжение"
            else:
                L = L0
                eps = float(np.dot(u_vec[3 * j: 3 * j + 3] - u_vec[3 * i: 3 * i + 3], e0)) / L0
                N = EF * eps
                f_el = N * e0
                kb = (EF / L0) * np.outer(e0, e0) + 1e-6 * I3
                st_txt = "Растяжение" if N >= 0 else "Сжатие"

            dofs = [3 * i, 3 * i + 1, 3 * i + 2, 3 * j, 3 * j + 1, 3 * j + 2]
            F_int[dofs[:3]] -= f_el
            F_int[dofs[3:]] += f_el
            K_tan[np.ix_(dofs, dofs)] += np.block([[kb, -kb], [-kb, kb]])

            res.append({
                "Стержень (КЭ 310)": idx + 1,
                "Узлы": f"{i + 1} – {j + 1}",
                "L0 (м)": round(L0, 4),
                "L кон. (м)": round(L, 4),
                "Усилие N (кН)": round(N, 5),
                "Состояние": st_txt,
            })
        return K_tan, F_int, res

    u = np.zeros(ndof)
    logs = []

    if steps == 0 or not geom_nl:
        K0, _, _ = assemble(u)
        u[free] = np.linalg.solve(K0[np.ix_(free, free)], F_tot[free])
        _, F_fin, res = assemble(u)
        logs.append("Выполнен линейный расчёт (шагов = 0).")
    else:
        n_sub = max(int(steps), 15)
        for k in range(1, n_sub + 1):
            lam = k / n_sub
            N_pre = max(0.0, (1.0 - lam) * 2.0)
            F_target = lam * F_tot
            for _ in range(40):
                Kt, Fi, _ = assemble(u, N_pre=N_pre)
                R = F_target - Fi
                rn = float(np.linalg.norm(R[free]))
                if rn < 1e-8 * max(float(np.linalg.norm(F_target[free])), 1.0) or rn < 1e-9:
                    break
                try:
                    du = np.linalg.solve(Kt[np.ix_(free, free)], R[free])
                    max_du = float(np.max(np.abs(du)))
                    if max_du > 0.25:
                        du *= (0.25 / max_du)
                    u[free] += du
                except np.linalg.LinAlgError:
                    break

        converged = False
        for _ in range(80):
            Kt, Fi, _ = assemble(u, N_pre=0.0)
            R = F_tot - Fi
            rn = float(np.linalg.norm(R[free]))
            if rn < 1e-10 * max(float(np.linalg.norm(F_tot[free])), 1.0) or rn < 1e-11:
                converged = True
                break
            try:
                du = np.linalg.solve(Kt[np.ix_(free, free)], R[free])
                max_du = float(np.max(np.abs(du)))
                if max_du > 0.15:
                    du *= (0.15 / max_du)
                u[free] += du
            except np.linalg.LinAlgError:
                break

        _, F_fin, res = assemble(u, N_pre=0.0)
        if converged:
            logs.append(f"КЭ 310 (ЛИРА-САПР): точное равновесие найдено (невязка < 1e-10, шагов: {n_sub}).")
        else:
            logs.append("⚠️ Равновесие достигнуто приближённо. Попробуйте увеличить число шагов.")

    return coords0 + u.reshape((n_nodes, 3)), u.reshape((n_nodes, 3)), pd.DataFrame(res), F_fin.reshape((n_nodes, 3)), logs
