import streamlit as st
import numpy as np
import pandas as pd
from part1 import SORTAMENT, generate_single_cable, run_solver
from part2 import render_results

st.set_page_config(page_title="Расчёт нелинейной нити (КЭ 310)", layout="wide")
st.title("Геометрически нелинейный расчёт гибкой нити (КЭ 310)")

sheet1, sheet2 = st.tabs(["1. Исходные данные", "2. Результаты расчёта"])

with sheet1:
    st.header("1. Геометрия, начальный провес и разбиение нити")
    c_s1, c_s2, c_s3 = st.columns(3)
    x_s = c_s1.number_input("Начало X1 (м)", value=0.0, step=1.0)
    y_s = c_s2.number_input("Начало Y1 (м)", value=0.0, step=1.0)
    z_s = c_s3.number_input("Начало Z1 (м)", value=0.0, step=1.0)

    c_e1, c_e2, c_e3 = st.columns(3)
    x_e = c_e1.number_input("Конец X2 (м)", value=20.0, step=1.0)
    y_e = c_e2.number_input("Конец Y2 (м)", value=0.0, step=1.0)
    z_e = c_e3.number_input("Конец Z2 (м)", value=0.0, step=1.0)

    c_p1, c_p2 = st.columns(2)
    sag_f0 = c_p1.number_input("Начальная стрелка провеса f0 (м)", min_value=0.0, value=2.0, step=0.1, format="%.3f")
    n_seg = c_p2.number_input("На сколько частей разбита нить (КЭ 310)", min_value=2, max_value=200, value=20, step=1)

    p_start = np.array([x_s, y_s, z_s], dtype=float)
    p_end = np.array([x_e, y_e, z_e], dtype=float)
    span = float(np.linalg.norm(p_end - p_start))
    coords0, elements, default_supports, mid_idx = generate_single_cable(p_start, p_end, sag_f0, n_seg)
    total_len = sum(float(np.linalg.norm(coords0[j] - coords0[i])) for i, j in elements)
    st.info(f"Пролёт по хорде: **{span:.3f} м** | Полная длина дуги нити: **{total_len:.3f} м** | Ср. шаг: **{total_len / n_seg:.3f} м**")

    st.header("2. Узлы, закрепления и узловые нагрузки")
    st.caption("Для каждого узла доступны 6 флажков закреплений (в расчёт передаются линейные связи **X, Y, Z**) и столбец сосредоточенной нагрузки **Pz (кН)**.")
    geom_sig = (round(x_s, 4), round(y_s, 4), round(z_s, 4), round(x_e, 4), round(y_e, 4), round(z_e, 4), round(sag_f0, 4), int(n_seg))
    node_rows = [
        {
            "Узел": idx + 1, "X (м)": round(pt[0], 4), "Y (м)": round(pt[1], 4), "Z (м)": round(pt[2], 4),
            "X": idx in default_supports, "Y": idx in default_supports, "Z": idx in default_supports,
            "UX": False, "UY": False, "UZ": False, "Pz (кН)": 0.0,
        }
        for idx, pt in enumerate(coords0)
    ]
    edited_nodes = st.data_editor(
        pd.DataFrame(node_rows), key=f"nodes_editor_{hash(geom_sig)}", use_container_width=True, height=220,
        disabled=["Узел", "X (м)", "Y (м)", "Z (м)"],
        column_config={
            "X": st.column_config.CheckboxColumn("X"), "Y": st.column_config.CheckboxColumn("Y"),
            "Z": st.column_config.CheckboxColumn("Z"), "UX": st.column_config.CheckboxColumn("UX"),
            "UY": st.column_config.CheckboxColumn("UY"), "UZ": st.column_config.CheckboxColumn("UZ"),
            "Pz (кН)": st.column_config.NumberColumn("Pz (кН)", format="%.3f"),
        }
    )

    st.header("3. Задание жёсткостей")
    stiff_mode = st.radio(
        "Вариант задания жёсткости:",
        ["Вариант 1: Выбор из сортамента", "Вариант 2: Ручной ввод характеристик EF (кН) и q (кН/м)"],
        index=1, horizontal=True
    )
    if stiff_mode == "Вариант 1: Выбор из сортамента":
        col_s1, col_s2 = st.columns([2, 1])
        prof = SORTAMENT[col_s1.selectbox("Выберите профиль / канат из сортамента:", list(SORTAMENT.keys()))]
        EF, q_self = prof["E"] * (prof["A_cm2"] * 1e-4), prof["q"]
        col_s2.metric("Жёсткость EF (кН)", f"{EF:,.1f}")
        st.caption(f"Площадь A = {prof['A_cm2']} см² | Собственный вес q = {q_self:.4f} кН/м")
    else:
        col_m1, col_m2 = st.columns(2)
        EF = col_m1.number_input("Продольная жёсткость EF (кН)", min_value=1.0, value=19557.0, step=100.0, format="%.1f")
        q_self = col_m2.number_input("Собственный вес q (кН/м)", min_value=0.0, value=0.015, step=0.001, format="%.4f")

    st.header("4. Нагрузки (распределённая и сосредоточенная в узел)")
    col_l1, col_l2 = st.columns(2)
    q_ext = col_l1.number_input("Распределённая нагрузка на нить q (кН/м)", value=-7.85, step=0.1, format="%.3f")
    add_sw = col_l2.checkbox("Учесть собственный вес (согласно жёсткости)", value=False)
    q_tot = q_ext - (q_self if add_sw else 0.0)

    col_u1, col_u2 = st.columns(2)
    target_node = col_u1.number_input("Номер узла для сосредоточенной силы Pz", min_value=1, max_value=len(coords0), value=int(mid_node + 1), step=1)
    nodal_Pz = col_u2.number_input("Сосредоточенная нагрузка в узел Pz (кН)", value=0.0, step=0.5, format="%.3f")
    st.caption(f"Суммарная погонная нагрузка по Z: **{q_tot:.4f} кН/м** | Узловая сила в узле №{int(target_node)}: **{nodal_Pz:.3f} кН**")

    st.header("5. Настройки нелинейного расчёта")
    col_n1, col_n2, col_n3 = st.columns(3)
    geom_nl = col_n1.checkbox("Геометрическая нелинейность", value=True)
    n_steps = col_n2.slider("Количество шагов", min_value=0, max_value=300, value=25)
    auto_step = col_n3.checkbox("Автоматический подбор шага", value=True)

with sheet2:
    if span == 0:
        st.error("Длина пролёта должна быть больше нуля.")
        st.stop()

    if st.button("▶ Выполнить расчёт и построить эпюры", type="primary"):
        st.session_state["run_single"] = True

    if st.session_state.get("run_single", False):
        coords_def, disp, df_el, reactions, logs = run_solver(
            coords0, elements, edited_nodes, EF, q_tot, int(target_node) - 1, nodal_Pz, geom_nl, n_steps, auto_step
        )
        render_results(coords0, elements, edited_nodes, disp, df_el, reactions, logs)
    else:
        st.info("Задайте параметры на первой вкладке и нажмите **«▶ Выполнить расчёт и построить эпюры»**.")
