"""Comparisons Streamlit tab renderer."""

from ui.pages.context import PageContext


def render(context: PageContext) -> None:
    """Render this tab using the shared, per-rerun application context."""
    context.bind(globals())

    # ============================================================
    # TAB 5: ПОРІВНЯННЯ ПЕРІОДІВ
    # ============================================================
    with tab5:
        st.subheader("🆚 Порівняння періодів")
        st.caption("Виберіть від 2 до 6 місяців. Дельта доступна лише при порівнянні рівно двох періодів.")
    
        all_months_sorted = sorted(df["month"].unique(), reverse=True)
        if len(all_months_sorted) < 2:
            st.info("Потрібно щонайменше два місяці даних.")
        else:
            max_n = min(6, len(all_months_sorted))
            n_options = list(range(2, max_n + 1))
            if not n_options:
                st.info(f"Недостатньо місяців з даними (доступно {len(all_months_sorted)}).")
            else:
                n_periods = st.radio("Кількість періодів", options=n_options, index=0, horizontal=True, key="cmp_n_periods")
    
                if n_periods <= 3:
                    cols = st.columns(n_periods)
                else:
                    cols = []
                    for _ in range((n_periods + 2) // 3):
                        row_cols = st.columns(3)
                        for c in row_cols:
                            if len(cols) < n_periods: cols.append(c)
    
                periods = []
                for i in range(n_periods):
                    with cols[i]:
                        default_idx = min(i, len(all_months_sorted) - 1)
                        p = st.selectbox(f"Період {chr(65 + i)}", options=all_months_sorted,
                            format_func=lambda x: pd.Period(x).strftime("%m.%Y"),
                            index=default_idx, key=f"cmp_period_{i}")
                        periods.append(p)
    
                if len(set(periods)) < len(periods):
                    st.warning("⚠️ Оберіть різні періоди — є дублікати.")
                else:
                    today_ym = today.strftime("%Y-%m")
                    any_current = today_ym in periods
                    cutoff_day = None
                    if any_current:
                        cur_df = with_data(df[(df["month"] == today_ym) & (df["operation"] == "Тотал")])
                        cur_df = cur_df[cur_df["date"] <= today]
                        cutoff_day = min(int(cur_df["date"].max().day), today.day) if not cur_df.empty else today.day
    
                    def _apply_cutoff(frame, period_str, cutoff):
                        if cutoff is None: return frame
                        pd_days = pd.Period(period_str).days_in_month
                        eff = min(cutoff, pd_days)
                        return frame[frame["date"].dt.day <= eff]
    
                    def _eff_day(period_str, cutoff):
                        if cutoff is None: return None
                        return min(cutoff, pd.Period(period_str).days_in_month)
    
                    def _period_metrics(period_str, cutoff=None):
                        mask = (df["month"] == period_str) & (df["operation"] == "Тотал")
                        p_df = with_data(df[mask]); p_df = p_df[p_df["date"] <= today]
                        if p_df.empty: return None
                        p_df = _apply_cutoff(p_df, period_str, cutoff)
                        if p_df.empty: return None
                        daily = p_df.groupby("date")["value"].sum()
                        s_true = float(p_df["sum_true"].sum()); s_false = float(p_df["sum_false"].sum())
                        ratio = s_true + s_false
                        return {"total": float(daily.sum()), "avg": float(daily.mean()) if not daily.empty else 0.0,
                                "peak": float(daily.max()) if not daily.empty else 0.0, "days": int(len(daily)),
                                "approval": (s_true / ratio * 100) if ratio > 0 else None}
    
                    labels = []
                    for p in periods:
                        lbl = pd.Period(p).strftime("%m.%Y")
                        eff = _eff_day(p, cutoff_day)
                        if eff is not None: lbl += f" (до {eff:02d}.{pd.Period(p).month:02d})"
                        labels.append(lbl)
    
                    if any_current and cutoff_day is not None:
                        parts = [f"**{pd.Period(p).strftime('%m.%Y')}** до **{_eff_day(p, cutoff_day):02d}-го дня**" for p in periods]
                        st.caption("⚖️ Один із періодів ще не завершено. Обрізано: " + ", ".join(parts) + ".")
                    else:
                        st.caption("📊 Усі періоди завершені — порівняння повних місяців.")
    
                    metrics = [_period_metrics(p, cutoff_day) for p in periods]
    
                    if all(m is None for m in metrics):
                        st.info("Жоден із вибраних періодів не має даних.")
                    elif n_periods == 2:
                        ma, mb = metrics[0], metrics[1]
                        if ma is None or mb is None:
                            st.info("Один із періодів не має даних.")
                        else:
                            def _delta(a, b):
                                if a is None or b is None or b == 0: return "—"
                                return f"{(a - b) / b * 100:+.1f}%"
                            label_a, label_b = labels[0], labels[1]
                            comp_rows = [
                                {"Метрика": "Всього", "A": f"{ma['total']:,.0f}", "B": f"{mb['total']:,.0f}",
                                 "Δ (A vs B)": _delta(ma['total'], mb['total'])},
                                {"Метрика": "Середнє/день", "A": f"{ma['avg']:.0f}", "B": f"{mb['avg']:.0f}",
                                 "Δ (A vs B)": _delta(ma['avg'], mb['avg'])},
                                {"Метрика": "Пік", "A": f"{ma['peak']:,.0f}", "B": f"{mb['peak']:,.0f}",
                                 "Δ (A vs B)": _delta(ma['peak'], mb['peak'])},
                                {"Метрика": "Днів з даними", "A": f"{ma['days']}", "B": f"{mb['days']}", "Δ (A vs B)": "—"},
                                {"Метрика": "Погодження, %",
                                 "A": f"{ma['approval']:.1f}%" if ma['approval'] is not None else "—",
                                 "B": f"{mb['approval']:.1f}%" if mb['approval'] is not None else "—",
                                 "Δ (A vs B)": _delta(ma['approval'], mb['approval'])
                                    if ma['approval'] is not None and mb['approval'] is not None else "—"},
                            ]
                            st.markdown(f"**A** = `{label_a}` &nbsp;·&nbsp; **B** = `{label_b}`")
                            st.dataframe(pd.DataFrame(comp_rows), use_container_width=True, hide_index=True)
                    else:
                        st.info("ℹ️ Дельта доступна лише при порівнянні **2 періодів**. Для 3+ — окремі таблиці метрик.")
                        for row_start in range(0, n_periods, 3):
                            row_indices = list(range(row_start, min(row_start + 3, n_periods)))
                            row_cols = st.columns(len(row_indices))
                            for col_idx, i in enumerate(row_indices):
                                p = periods[i]; lbl = labels[i]; m = metrics[i]
                                with row_cols[col_idx]:
                                    st.markdown(f"**{chr(65 + i)} · {lbl}**")
                                    if m is None: st.warning("Немає даних.")
                                    else:
                                        compact = [
                                            {"Метрика": "Всього", "Значення": f"{m['total']:,.0f}"},
                                            {"Метрика": "Середнє/день", "Значення": f"{m['avg']:.0f}"},
                                            {"Метрика": "Пік", "Значення": f"{m['peak']:,.0f}"},
                                            {"Метрика": "Днів", "Значення": f"{m['days']}"},
                                            {"Метрика": "Погодж., %", "Значення": f"{m['approval']:.1f}%" if m['approval'] is not None else "—"},
                                        ]
                                        st.dataframe(pd.DataFrame(compact), use_container_width=True, hide_index=True)
    
                    daily_data = []
                    for p, lbl, m in zip(periods, labels, metrics):
                        if m is None: continue
                        daily_df = with_data(df[(df["month"] == p) & (df["operation"] == "Тотал")])
                        daily_df = daily_df[daily_df["date"] <= today]
                        daily_df = _apply_cutoff(daily_df, p, cutoff_day)
                        if daily_df.empty: continue
                        agg = daily_df.groupby("date")["value"].sum().reset_index()
                        agg["day"] = agg["date"].dt.day; agg["period"] = lbl
                        daily_data.append(agg[["day", "value", "period"]])
    
                    if daily_data:
                        st.subheader("📈 Порівняльна динаміка по днях місяця")
                        compare_days = pd.concat(daily_data, ignore_index=True)
                        fig_compare = px.line(compare_days, x="day", y="value", color="period", markers=True,
                            labels={"day": "День місяця", "value": "Кількість", "period": "Період"},
                            title="Порівняння по днях місяця (Тотал)")
                        fig_compare.update_layout(height=420, margin=dict(l=10, r=10, t=40, b=10))
                        st.plotly_chart(fig_compare, use_container_width=True)
    
                    ops_data_dict = {}
                    for p, lbl, m in zip(periods, labels, metrics):
                        if m is None: continue
                        ops_df = with_data(df[(df["month"] == p) & (df["operation"] != "Тотал")])
                        ops_df = ops_df[ops_df["date"] <= today]
                        ops_df = _apply_cutoff(ops_df, p, cutoff_day)
                        ops_data_dict[lbl] = ops_df.groupby("operation")["value"].sum()
    
                    ops_compare = pd.DataFrame(ops_data_dict).fillna(0)
                    if not ops_compare.empty:
                        st.subheader("📊 Порівняння по операціях")
                        ops_long = ops_compare.reset_index().melt(id_vars="operation", var_name="Період", value_name="Кількість")
                        fig_ops_cmp = px.bar(ops_long, x="operation", y="Кількість", color="Період", barmode="group",
                            labels={"operation": "Операція", "Кількість": "Кількість"},
                            title="Порівняння операцій між періодами")
                        fig_ops_cmp.update_layout(height=420, margin=dict(l=10, r=10, t=20, b=10))
                        st.plotly_chart(fig_ops_cmp, use_container_width=True)
    
    
