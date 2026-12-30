"""Operations Streamlit tab renderer."""

from ui.pages.context import PageContext


def render(context: PageContext) -> None:
    """Render this tab using the shared, per-rerun application context."""
    context.bind(globals())

    # ============================================================
    # TAB 3: ОПЕРАЦІЇ
    # ============================================================
    with tab3:
        st.subheader("🧩 Аналіз операцій")
        approval_help = None
        if operation_mode != "Тотал":
            approval_help = (
                "Графік і таблиця показують усі операції, а не лише вибрані зліва. "
                "Загальні фільтри по днях при цьому діють: у режимі «Вибрані операції» "
                "дні проходять відбір за вибраними операціями, але в самому рейтингу "
                "залишаються всі операції. Пунктирна лінія — загальний коефіцієнт "
                "усіх операцій на відібраних датах."
            )
        st.subheader("✅ Коефіцієнт погоджень по операціях", help=approval_help)
        if not approval_by_op.empty:
            # Variant A: the ranking and its reference line always use all operations.
            total_true = float(period_ops["sum_true"].sum()) if not period_ops.empty else 0.0
            total_false = float(period_ops["sum_false"].sum()) if not period_ops.empty else 0.0
            total_ratio_ops = total_true + total_false
            total_rate = (total_true / total_ratio_ops * 100) if total_ratio_ops > 0 else None
    
            approval_by_op_display = approval_by_op.copy()
            approval_by_op_display["tier"] = approval_by_op_display["approval_rate"].apply(approval_rate_tier)
            fig_approval = px.bar(approval_by_op_display, x="operation", y="approval_rate",
                color="tier", color_discrete_map=APPROVAL_TIER_COLOR_MAP,
                text=approval_by_op_display["approval_rate"].astype(str) + "%",
                labels={"operation": "Операція", "approval_rate": "Коефіцієнт, %", "tier": "Категорія"},
                title="Коефіцієнт погоджень по операціях",
                category_orders={"operation": approval_by_op_display["operation"].tolist()})
            fig_approval.update_traces(textposition="outside", width=0.55)
            max_rate = approval_by_op_display["approval_rate"].max()
            fig_approval.update_layout(height=360, margin=dict(l=10, r=10, t=20, b=10),
                yaxis=dict(range=[0, max(105, max_rate * 1.12)]), bargap=0.45, legend_title_text="Категорія")
    
            if total_rate is not None:
                total_rate_color = approval_rate_color(total_rate) or KPO_RED
                fig_approval.add_hline(y=total_rate, line_dash="dash", line_color=total_rate_color, line_width=2.5)
                fig_approval.add_trace(go.Scatter(x=[None], y=[None], mode='lines',
                    line=dict(color=total_rate_color, width=2.5, dash='dash'),
                    name=f"Загальний рівень: {total_rate:.1f}%", showlegend=True))
    
            st.plotly_chart(fig_approval, use_container_width=True)
    
            with st.expander("📋 Таблиця по операціях", expanded=False):
                st.dataframe(approval_by_op[["operation", "sum_true", "sum_false", "total", "approval_rate"]].rename(columns={
                    "operation": "Операція", "sum_true": "Погоджено (TRUE)", "sum_false": "Відхилено (FALSE)",
                    "total": "Всього", "approval_rate": "Коефіцієнт, %"}),
                    use_container_width=True, hide_index=True)
        else:
            st.info("Немає даних для розрахунку коефіцієнта погоджень за вибраний період.")
    
        st.subheader("🌡️ Теплова карта коефіцієнта погоджень (Операція × Місяць)")
        st.caption("ℹ️ Карта показує повний період без урахування фільтрів по днях.")
    
        if period_mode == "За місяцями":
            _heat_period_mask = df["year"].isin(selected_years) & df["month"].isin(selected_months)
        else:
            _heat_period_mask = (df["date"] >= custom_range[0]) & (df["date"] <= custom_range[1])
        _heat_period_mask &= df["date"] <= today
    
        tf_heat = df[_heat_period_mask].groupby(["month", "operation"], as_index=False)[["sum_true", "sum_false"]].sum()
        if not tf_heat.empty:
            tf_heat["total"] = tf_heat["sum_true"] + tf_heat["sum_false"]
            tf_heat = tf_heat[tf_heat["total"] > 0]
            if not tf_heat.empty:
                tf_heat["rate"] = tf_heat["sum_true"] / tf_heat["total"] * 100
                tf_heat["month_label"] = tf_heat["month"].apply(lambda x: pd.Period(x).strftime("%m.%Y"))
                heat_rate_pivot = tf_heat.pivot_table(index="month_label", columns="operation", values="rate", aggfunc="mean")
                cols = heat_rate_pivot.columns.tolist()
                if "Тотал" in cols:
                    cols.remove("Тотал"); cols = ["Тотал"] + cols
                    heat_rate_pivot = heat_rate_pivot[cols]
                def _sort_ml(ms):
                    try: return datetime.strptime(ms, "%m.%Y")
                    except Exception: return datetime(1900, 1, 1)
                heat_rate_pivot = heat_rate_pivot.reindex(sorted(heat_rate_pivot.index, key=_sort_ml))
    
                fig_approval_heat = px.imshow(heat_rate_pivot, text_auto=".1f", aspect="auto",
                    labels=dict(x="Операція", y="Місяць", color="Коефіцієнт, %"),
                    color_continuous_scale="RdYlGn", zmin=0, zmax=100)
                heatmap_height = max(420, min(2400, len(heat_rate_pivot.index) * 38))
                fig_approval_heat.update_layout(height=heatmap_height, margin=dict(l=10, r=10, t=20, b=10))
                fs = 12 if len(heat_rate_pivot.index) <= 12 else (10 if len(heat_rate_pivot.index) <= 24 else 8)
                fig_approval_heat.update_traces(textfont=dict(size=fs))
                st.plotly_chart(fig_approval_heat, use_container_width=True)
                st.caption(f"🔴 <{APPROVAL_WARN_THRESHOLD}% 🟡 {APPROVAL_WARN_THRESHOLD}-{APPROVAL_GOOD_THRESHOLD}% 🟢 >{APPROVAL_GOOD_THRESHOLD}%")
            else: st.info("Немає даних для теплової карти за вибраний період.")
        else: st.info("Немає даних для теплової карти.")
    
        st.divider()
    
        if operation_mode == "Тотал": ops_data = period_ops
        else: ops_data = with_data(filtered[filtered["operation"] != "Тотал"])
    
        if not ops_data.empty:
            st.subheader("📊 Структура операцій (за період)")
            ops_structure = ops_data.groupby("operation")["value"].sum().reset_index().sort_values("value", ascending=False)
            ops_structure["percent"] = (ops_structure["value"] / ops_structure["value"].sum() * 100).round(1)
            ops_structure["text"] = ops_structure["percent"].astype(str) + "%"
            fig_ops_structure = px.bar(ops_structure, x="value", y="operation", text="text", orientation="h",
                labels={"value": "Кількість", "operation": "Операція"}, title="Структура за період")
            fig_ops_structure.update_traces(textposition="outside")
            fig_ops_structure.update_layout(height=360, margin=dict(l=10, r=10, t=20, b=10),
                yaxis={"categoryorder": "total descending"})
            st.plotly_chart(fig_ops_structure, use_container_width=True)
    
            st.subheader("📈 Динаміка структури операцій по місяцях")
            ops_monthly = ops_data.groupby(["month", "operation"])["value"].sum().reset_index()
            ops_monthly["month_label"] = ops_monthly["month"].apply(lambda x: pd.Period(x).strftime("%m.%Y"))

            # Keep one consistent stack/legend order across all months:
            # operations with the largest total volume in the selected period come first.
            operation_order = (
                ops_monthly.groupby("operation")["value"]
                .sum()
                .sort_values(ascending=False, kind="stable")
                .index.tolist()
            )
            fig_stacked = px.bar(
                ops_monthly,
                x="month_label",
                y="value",
                color="operation",
                barmode="stack",
                category_orders={"operation": operation_order},
                labels={"month_label": "Місяць", "value": "Кількість", "operation": "Операція"},
                title="Структура операцій по місяцях",
            )
            fig_stacked.update_layout(height=400, margin=dict(l=10, r=10, t=20, b=10))
            st.plotly_chart(fig_stacked, use_container_width=True)
    
            st.subheader("📊 Pareto аналіз операцій")
            pareto_data = ops_structure.copy().sort_values("value", ascending=False)
            pareto_data["cumulative_percent"] = pareto_data["value"].cumsum() / pareto_data["value"].sum() * 100
            fig_pareto = go.Figure()
            fig_pareto.add_trace(go.Bar(x=pareto_data["operation"], y=pareto_data["value"], name="Кількість", marker_color=KPO_CYAN, yaxis="y"))
            fig_pareto.add_trace(go.Scatter(x=pareto_data["operation"], y=pareto_data["cumulative_percent"],
                name="Накопичувальна частка, %", mode="lines+markers", marker_color=KPO_AMBER, yaxis="y2"))
            fig_pareto.add_shape(type="line", xref="paper", x0=0, x1=1, yref="y2", y0=80, y1=80,
                line=dict(color="gray", dash="dash"))
            fig_pareto.add_annotation(xref="paper", x=1, yref="y2", y=80, text="80%",
                showarrow=False, xanchor="right", yshift=8)
            fig_pareto.update_layout(title="Pareto операцій", xaxis_title="Операція",
                yaxis=dict(title="Кількість", side="left", showgrid=True),
                yaxis2=dict(title="Накопичувальна частка, %", overlaying="y", side="right", range=[0, 100]),
                legend=dict(x=0.8, y=0.9), height=400, margin=dict(l=10, r=10, t=20, b=10))
            st.plotly_chart(fig_pareto, use_container_width=True)
    
            if operation_mode != "Тотал" and len(selected_operations) > 1:
                st.subheader("📈 Порівняння вибраних операцій")
                fig_compare_ops = px.line(filtered, x="date", y="value", color="operation", markers=True,
                    labels={"date": "Дата", "value": "Кількість", "operation": "Операція"},
                    title="Динаміка вибраних операцій")
                fig_compare_ops.update_xaxes(tickformat="%d.%m", title_text="Дата")
                fig_compare_ops.update_layout(height=400, margin=dict(l=10, r=10, t=20, b=10))
                st.plotly_chart(fig_compare_ops, use_container_width=True)
        else:
            st.info("Немає даних про окремі операції для вибраного періоду.")
    
    
