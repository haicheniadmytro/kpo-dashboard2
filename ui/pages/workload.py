"""Workload Streamlit tab renderer."""

from ui.pages.context import PageContext


def render(context: PageContext) -> None:
    """Render this tab using the shared, per-rerun application context."""
    context.bind(globals())

    # ============================================================
    # TAB 4: НАВАНТАЖЕННЯ
    # ============================================================
    with tab4:
        st.subheader("📅 Аналіз навантаження")
        st.subheader("📊 Середнє навантаження за днями тижня")
        daily_sum = filtered_stats.groupby("date")["value"].sum().reset_index()
        daily_sum["weekday_ua"] = daily_sum["date"].dt.day_name().map(WEEKDAY_UA)
        weekday_avg = daily_sum.groupby("weekday_ua")["value"].mean().reindex(WEEKDAY_ORDER_UA).reset_index()
        weekday_avg.columns = ["weekday", "avg_value"]
        weekday_avg["avg_value"] = weekday_avg["avg_value"].fillna(0)
        fig_weekday_avg = px.bar(weekday_avg, x="weekday", y="avg_value",
            text=weekday_avg["avg_value"].round(1).astype(str),
            labels={"weekday": "День тижня", "avg_value": "Середня кількість"},
            title="Середня кількість операцій по днях тижня")
        fig_weekday_avg.update_traces(textposition="outside")
        fig_weekday_avg.update_layout(height=360, margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig_weekday_avg, use_container_width=True)
    
        st.subheader("📅 Будні vs вихідні")
        week_data = filtered.assign(
            period_type=filtered["is_weekend"].map({False: "Будні", True: "Вихідні"})
        ).groupby(["month", "period_type"], as_index=False)["value"].sum()
        week_data["month_total"] = week_data.groupby("month")["value"].transform("sum")
        week_data["percent"] = (week_data["value"] / week_data["month_total"] * 100).round(1)
        week_data["text"] = week_data["percent"].astype(str) + "%"
        week_data["month_label"] = week_data["month"].apply(lambda x: pd.Period(x).strftime("%m.%Y"))
        fig_week = px.bar(week_data, x="month_label", y="value", color="period_type", barmode="group",
            text="text", labels={"month_label": "Місяць", "value": "Кількість", "period_type": ""})
        fig_week.update_traces(textposition="outside")
        fig_week.update_layout(height=380, margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig_week, use_container_width=True)
    
        st.subheader("🌡️ Теплова карта навантаження (Місяць × День тижня)")
        st.caption("ℹ️ Карта показує повний період без урахування фільтрів по днях.")
    
        daily_heat = with_data(df[df["operation"] == "Тотал"]).copy()
        daily_heat = daily_heat[daily_heat["date"] <= today]
        if period_mode == "За місяцями":
            daily_heat = daily_heat[daily_heat["month"].isin(selected_months)]
        else:
            daily_heat = daily_heat[(daily_heat["date"] >= custom_range[0]) & (daily_heat["date"] <= custom_range[1])]
        daily_heat = daily_heat.groupby("date")["value"].sum().reset_index()
        daily_heat["month_label"] = daily_heat["date"].dt.strftime("%m.%Y")
        daily_heat["weekday_ua"] = daily_heat["date"].dt.day_name().map(WEEKDAY_UA)
        heat_data = daily_heat.groupby(["month_label", "weekday_ua"])["value"].mean().reset_index()
        heat_pivot = heat_data.pivot(index="month_label", columns="weekday_ua", values="value").fillna(0)
        heat_pivot = heat_pivot.reindex(columns=WEEKDAY_ORDER_UA)
    
        def _sort_m(ms):
            try: return datetime.strptime(ms, "%m.%Y")
            except Exception: return datetime(1900, 1, 1)
        heat_pivot = heat_pivot.reindex(sorted(heat_pivot.index, key=_sort_m))
        heatmap_height = max(420, min(2400, len(heat_pivot.index) * 38))
        fig_heatmap = px.imshow(heat_pivot, text_auto=".1f", aspect="auto",
            labels=dict(x="День тижня", y="Місяць", color="Середня кількість"),
            color_continuous_scale=KPO_HEAT_SCALE)
        fig_heatmap.update_layout(height=heatmap_height, margin=dict(l=10, r=10, t=20, b=10))
        fs = 12 if len(heat_pivot.index) <= 12 else (10 if len(heat_pivot.index) <= 24 else 8)
        fig_heatmap.update_traces(textfont=dict(size=fs))
        st.plotly_chart(fig_heatmap, use_container_width=True)
    
        st.subheader("📊 Стабільність навантаження")
        col1, col2, col3 = st.columns(3)
        col1.markdown(custom_metric("Середнє за день", f"{daily_avg:.0f}" if daily_avg > 0 else "—"), unsafe_allow_html=True)
        col2.markdown(custom_metric("Стандартне відхилення", f"{std:.1f}" if std > 0 else "—"), unsafe_allow_html=True)
        col3.markdown(custom_metric("Коефіцієнт варіації (CV)", f"{cv:.1f}%" if cv > 0 else "—"), unsafe_allow_html=True)
    
        st.subheader("📊 Розподіл відхилень від середнього (крива щільності)")
        daily_totals = filtered_stats.groupby("date")["value"].sum().reset_index()
        daily_totals["is_weekend"] = daily_totals["date"].dt.dayofweek >= 5
        if len(daily_totals) >= 3:
            mean_all = daily_totals["value"].mean()
            daily_totals["dev_all"] = (daily_totals["value"] - mean_all) / mean_all * 100
            wd_local = daily_totals["is_weekend"] == False
            we_local = daily_totals["is_weekend"] == True
            mean_wd = daily_totals.loc[wd_local, "value"].mean() if wd_local.any() else None
            mean_we = daily_totals.loc[we_local, "value"].mean() if we_local.any() else None
            daily_totals["dev_weekday"] = None
            if mean_wd is not None and mean_wd != 0:
                daily_totals.loc[wd_local, "dev_weekday"] = ((daily_totals.loc[wd_local, "value"] - mean_wd) / mean_wd * 100)
            daily_totals["dev_weekend"] = None
            if mean_we is not None and mean_we != 0:
                daily_totals.loc[we_local, "dev_weekend"] = ((daily_totals.loc[we_local, "value"] - mean_we) / mean_we * 100)
            dev_data, group_names = [], []
            dev_all = daily_totals["dev_all"].dropna().values
            if len(dev_all) > 1: dev_data.append(dev_all); group_names.append("Всі дні")
            dev_wd = daily_totals.loc[wd_local, "dev_weekday"].dropna().values if wd_local.any() else np.array([])
            if len(dev_wd) > 1: dev_data.append(dev_wd); group_names.append("Будні")
            dev_we = daily_totals.loc[we_local, "dev_weekend"].dropna().values if we_local.any() else np.array([])
            if len(dev_we) > 1: dev_data.append(dev_we); group_names.append("Вихідні")
    
            if dev_data:
                fig_density = go.Figure()
                colors = {"Всі дні": KPO_CYAN, "Будні": KPO_GREEN, "Вихідні": KPO_AMBER}
                max_density = 0
                for gn, data in zip(group_names, dev_data):
                    if len(data) > 1:
                        x_min, x_max = data.min() - 10, data.max() + 10
                        x_grid = np.linspace(x_min, x_max, 200)
                        density = gaussian_kde_np(data, x_grid)
                        max_density = max(max_density, max(density))
                        line_dash = "dash" if len(data) < 5 else "solid"
                        disp = f"{gn} (n={len(data)}, орієнтир)" if len(data) < 5 else gn
                        fig_density.add_trace(go.Scatter(x=x_grid, y=density, mode='lines', name=disp,
                            line=dict(color=colors.get(gn, "gray"), width=2.5, dash=line_dash), fill='none'))
                if max_density > 0:
                    fig_density.add_trace(go.Scatter(x=[0, 0], y=[0, max_density * 1.1], mode='lines',
                        name='Середнє (0%)', line=dict(color=KPO_RED, width=2, dash='dash'), showlegend=True))
                    median_all = np.median(dev_all) if len(dev_all) > 0 else None
                    if median_all is not None:
                        fig_density.add_trace(go.Scatter(x=[median_all, median_all], y=[0, max_density * 1.1],
                            mode='lines', name=f'Медіана ({median_all:.1f}%)',
                            line=dict(color=KPO_TEXT, width=2, dash='dash'), showlegend=True))
                fig_density.update_layout(title="Криві щільності відхилень",
                    xaxis_title="Відхилення, %", yaxis_title="Щільність", height=400,
                    margin=dict(l=10, r=10, t=40, b=10))
                st.plotly_chart(fig_density, use_container_width=True)
    
                density_stats = analyze_density(group_names, dev_data)
                if density_stats:
                    st.markdown("**📊 Статистика розподілу**")
                    for name, s in density_stats.items():
                        with st.expander(f"{name} — {s['reliability_txt']}", expanded=False):
                            st.write(f"**Розкид:** {s['width_txt']}")
                            st.write(f"**Форма:** {s['skew_txt']}")
                            st.write(f"**Пік:** {s['peak']:+.1f}% (частота {s['peak_pct']:.0f}%, {s['peak_count']} днів)")
                            st.write(f"**Медіана:** {s['median']:+.1f}% · **IQR:** {s['iqr']:.1f}%")
                            st.write(f"**Діапазон:** [{s['min']:+.1f}%; {s['max']:+.1f}%]")
            else:
                st.info("Недостатньо даних для побудови кривих щільності.")
        else:
            st.info("Недостатньо даних для аналізу розподілу.")
    
    
