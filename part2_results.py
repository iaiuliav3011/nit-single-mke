import streamlit as st
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

def _build_lines(pts, elements):
    xs, ys, zs = [], [], []
    for i, j in elements:
        xs.extend([pts[i, 0], pts[j, 0], None])
        ys.extend([pts[i, 1], pts[j, 1], None])
        zs.extend([pts[i, 2], pts[j, 2], None])
    return xs, ys, zs

def render_results(coords0, elements, edited_nodes, disp, df_elements, reactions, logs):
    for msg in logs:
        st.warning(msg) if "⚠️" in msg else st.success(msg)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Макс. прогиб ΔZ (м)", f"{np.min(disp[:, 2]):.4f}")
    m2.metric("Макс. перемещение ΔX (м)", f"{np.max(np.abs(disp[:, 0])):.4f}")
    m3.metric("Макс. перемещение ΔY (м)", f"{np.max(np.abs(disp[:, 1])):.4f}")
    m4.metric("Макс. усилие N (кН)", f"{df_elements['Усилие N (кН)'].max():.3f}" if not df_elements.empty else "0.0")

    st.subheader("3D-модель нити")
    vis_col1, vis_col2 = st.columns([1, 3])
    scale = vis_col1.slider("Масштаб отображения прогибов", 1.0, 50.0, 1.0, 0.5)
    show_nums = vis_col2.checkbox("Показывать номера узлов на 3D-схеме", value=False)

    coords_vis = coords0 + disp * scale
    fig_3d = go.Figure()
    x0, y0, z0 = _build_lines(coords0, elements)
    fig_3d.add_trace(go.Scatter3d(x=x0, y=y0, z=z0, mode="lines", line=dict(color="gray", width=2, dash="dash"), name="Исходная геометрия", hoverinfo="skip"))
    x1, y1, z1 = _build_lines(coords_vis, elements)
    fig_3d.add_trace(go.Scatter3d(x=x1, y=y1, z=z1, mode="lines+markers", line=dict(color="royalblue", width=5), marker=dict(size=3, color="royalblue"), name="Деформированная нить"))

    sup_mask = edited_nodes["X"] | edited_nodes["Y"] | edited_nodes["Z"]
    fig_3d.add_trace(go.Scatter3d(x=coords_vis[sup_mask, 0], y=coords_vis[sup_mask, 1], z=coords_vis[sup_mask, 2], mode="markers", marker=dict(size=7, color="red", symbol="diamond"), name="Опоры"))
    if show_nums:
        fig_3d.add_trace(go.Scatter3d(x=coords_vis[:, 0], y=coords_vis[:, 1], z=coords_vis[:, 2], mode="text", text=[str(k + 1) for k in range(len(coords_vis))], textposition="top center", textfont=dict(size=10, color="black"), name="Узлы"))

    fig_3d.update_layout(scene=dict(xaxis_title="X (м)", yaxis_title="Y (м)", zaxis_title="Z (м)", aspectmode="data"), height=460, margin=dict(l=0, r=0, b=0, t=20))
    st.plotly_chart(fig_3d, use_container_width=True)

    st.subheader("Плоские 2D-эпюры продольных сил N и прогибов по осям X и Z")
    show_vals = st.checkbox("Показывать числовые подписи на эпюрах", value=True)

    node_ids = np.arange(1, len(coords0) + 1)
    n_bars_x, n_bars_y = [], []
    n_mid_x, n_mid_y, n_mid_txt = [], [], []

    for idx, (i, j) in enumerate(elements):
        u1, u2 = i + 1, j + 1
        N_val = float(df_elements.loc[idx, "Усилие N (кН)"])
        n_bars_x.extend([u1, u2, None])
        n_bars_y.extend([N_val, N_val, None])
        n_mid_x.append(0.5 * (u1 + u2))
        n_mid_y.append(N_val)
        n_mid_txt.append(f"{N_val:.1f}")

    fig_2d = make_subplots(
        rows=3, cols=1,
        subplot_titles=(
            "Эпюра продольных сил N (кН)",
            "Эпюра перемещений по оси X — ΔX (м)",
            "Эпюра прогибов по оси Z — ΔZ (м)",
        ),
        vertical_spacing=0.14,
    )

    # 1. Эпюра N
    fig_2d.add_trace(go.Scatter(x=n_bars_x, y=n_bars_y, mode="lines", fill="tozeroy", line=dict(color="royalblue", width=2.5), name="N"), row=1, col=1)
    if show_vals:
        fig_2d.add_trace(go.Scatter(x=n_mid_x, y=n_mid_y, mode="text", text=n_mid_txt, textposition="top center", textfont=dict(size=9, color="navy")), row=1, col=1)

    # 2. Эпюра ΔX
    mode_pts = "lines+markers+text" if show_vals else "lines+markers"
    fig_2d.add_trace(go.Scatter(
        x=node_ids, y=disp[:, 0], mode=mode_pts, fill="tozeroy",
        line=dict(color="mediumseagreen", width=2.5), marker=dict(size=5),
        text=[f"{v:.4f}" for v in disp[:, 0]], textposition="top center", textfont=dict(size=9, color="darkgreen"), name="ΔX"
    ), row=2, col=1)

    # 3. Эпюра ΔZ
    fig_2d.add_trace(go.Scatter(
        x=node_ids, y=disp[:, 2], mode=mode_pts, fill="tozeroy",
        line=dict(color="crimson", width=2.5), marker=dict(size=5),
        text=[f"{v:.4f}" for v in disp[:, 2]], textposition="bottom center", textfont=dict(size=9, color="darkred"), name="ΔZ"
    ), row=3, col=1)

    # Настройка осей: подпись каждого номера узла и сводка значений внизу
    n_min, n_max = float(df_elements["Усилие N (кН)"].min()), float(df_elements["Усилие N (кН)"].max())
    dx_min, dx_max = float(np.min(disp[:, 0])), float(np.max(disp[:, 0]))
    dz_min, dz_max = float(np.min(disp[:, 2])), float(np.max(disp[:, 2]))

    fig_2d.update_xaxes(tickmode="linear", tick0=1, dtick=1, showgrid=True)
    fig_2d.update_xaxes(title_text=f"Узлы (1..{len(coords0)}) | N мин = {n_min:.2f} кН, N макс = {n_max:.2f} кН", row=1, col=1)
    fig_2d.update_xaxes(title_text=f"Узлы (1..{len(coords0)}) | ΔX мин = {dx_min:.4f} м, ΔX макс = {dx_max:.4f} м", row=2, col=1)
    fig_2d.update_xaxes(title_text=f"Узлы (1..{len(coords0)}) | ΔZ мин = {dz_min:.4f} м, ΔZ макс = {dz_max:.4f} м", row=3, col=1)

    fig_2d.update_yaxes(title_text="N (кН)", row=1, col=1, showgrid=True)
    fig_2d.update_yaxes(title_text="ΔX (м)", row=2, col=1, showgrid=True)
    fig_2d.update_yaxes(title_text="ΔZ (м)", row=3, col=1, showgrid=True)

    fig_2d.update_layout(height=880, showlegend=False, margin=dict(l=10, r=10, b=20, t=40))
    st.plotly_chart(fig_2d, use_container_width=True)

    st.subheader("Табличные результаты")
    t1, t2, t3 = st.tabs(["Усилия в стержнях", "Перемещения узлов", "Опорные реакции"])
    with t1:
        st.dataframe(df_elements, use_container_width=True, height=320)
    with t2:
        st.dataframe(pd.DataFrame({"Узел": node_ids, "ΔX (м)": np.round(disp[:, 0], 5), "ΔY (м)": np.round(disp[:, 1], 5), "ΔZ (м)": np.round(disp[:, 2], 5)}), use_container_width=True, height=320)
    with t3:
        st.dataframe(pd.DataFrame({"Узел": node_ids[sup_mask], "Rx (кН)": np.round(reactions[sup_mask, 0], 4), "Ry (кН)": np.round(reactions[sup_mask, 1], 4), "Rz (кН)": np.round(reactions[sup_mask, 2], 4)}), use_container_width=True)
