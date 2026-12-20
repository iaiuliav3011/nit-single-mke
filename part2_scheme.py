import streamlit as st
import numpy as np
import plotly.graph_objects as go

def render_design_scheme(coords0, elements, edited_nodes, q_tot, target_node_idx, nodal_Pz):
    st.subheader("Расчётная схема с закреплениями и нагрузками")
    s_horiz = np.sqrt((coords0[:, 0] - coords0[0, 0]) ** 2 + (coords0[:, 1] - coords0[0, 1]) ** 2)
    z_vals = coords0[:, 2]
    z_range = max(float(np.max(z_vals) - np.min(z_vals)), 1.0)
    arrow_len = 0.22 * z_range

    fig_sch = go.Figure()
    fig_sch.add_trace(go.Scatter(
        x=s_horiz, y=z_vals, mode="lines+markers+text",
        line=dict(color="royalblue", width=3), marker=dict(size=6, color="royalblue"),
        text=[str(k + 1) for k in range(len(coords0))], textposition="bottom center",
        textfont=dict(size=9, color="black"), name="Нить (узлы и стержни)",
    ))

    sup_x, sup_y, sup_labels = [], [], []
    for idx, row in edited_nodes.iterrows():
        locks = [ax for ax in ("X", "Y", "Z") if row[ax]]
        if locks:
            sup_x.append(s_horiz[idx])
            sup_y.append(z_vals[idx])
            sup_labels.append(f"Узел {idx + 1} ({','.join(locks)})")

    if sup_x:
        fig_sch.add_trace(go.Scatter(
            x=sup_x, y=sup_y, mode="markers+text",
            marker=dict(size=14, color="red", symbol="triangle-up"),
            text=sup_labels, textposition="top center",
            textfont=dict(size=10, color="darkred"), name="Опорные закрепления",
        ))

    annotations = []
    if abs(q_tot) > 1e-9:
        sign_q = 1.0 if q_tot > 0 else -1.0
        for i, j in elements:
            sm, zm = 0.5 * (s_horiz[i] + s_horiz[j]), 0.5 * (z_vals[i] + z_vals[j])
            z_tail = zm - sign_q * arrow_len
            annotations.append(dict(x=sm, y=zm, ax=sm, ay=z_tail, xref="x", yref="y", axref="x", ayref="y", showarrow=True, arrowhead=2, arrowsize=1.1, arrowwidth=1.5, arrowcolor="darkorange"))
        s_mids = [0.5 * (s_horiz[i] + s_horiz[j]) for i, j in elements]
        z_tails = [0.5 * (z_vals[i] + z_vals[j]) - sign_q * arrow_len for i, j in elements]
        fig_sch.add_trace(go.Scatter(x=s_mids, y=z_tails, mode="lines", line=dict(color="darkorange", width=1.5, dash="dot"), name=f"Нагрузка q = {q_tot:.3f} кН/м"))
        mid_el = len(s_mids) // 2
        annotations.append(dict(x=s_mids[mid_el], y=z_tails[mid_el], text=f"q = {q_tot:.3f} кН/м", showarrow=False, yshift=12 if sign_q < 0 else -14, font=dict(color="darkorange", size=11)))

    nodal_forces = {}
    for idx, row in edited_nodes.iterrows():
        val = float(row["Pz (кН)"])
        if abs(val) > 1e-9:
            nodal_forces[idx] = nodal_forces.get(idx, 0.0) + val
    if 0 <= target_node_idx < len(coords0) and abs(nodal_Pz) > 1e-9:
        nodal_forces[target_node_idx] = nodal_forces.get(target_node_idx, 0.0) + float(nodal_Pz)

    for n_idx, p_val in nodal_forces.items():
        sign_p = 1.0 if p_val > 0 else -1.0
        sx, sz = s_horiz[n_idx], z_vals[n_idx]
        sz_tail = sz - sign_p * (arrow_len * 1.6)
        annotations.append(dict(x=sx, y=sz, ax=sx, ay=sz_tail, xref="x", yref="y", axref="x", ayref="y", showarrow=True, arrowhead=3, arrowsize=1.5, arrowwidth=2.5, arrowcolor="crimson"))
        annotations.append(dict(x=sx, y=sz_tail, text=f"Pz = {p_val:.2f} кН (узел {n_idx + 1})", showarrow=False, yshift=14 if sign_p < 0 else -16, font=dict(color="crimson", size=11)))

    fig_sch.update_layout(xaxis_title="Пролёт (м)", yaxis_title="Высота Z (м)", annotations=annotations, height=360, margin=dict(l=10, r=10, b=10, t=20), legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0))
    st.plotly_chart(fig_sch, use_container_width=True)
