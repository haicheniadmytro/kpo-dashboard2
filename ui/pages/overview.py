"""Overview Streamlit tab renderer."""

from ui.pages.context import PageContext


def render(context: PageContext) -> None:
    """Render this tab using the shared, per-rerun application context."""
    context.bind(globals())

    # ============================================================
    # TAB 1: OVERVIEW
    # ============================================================
    with tab1:
        total_weekday_val = float(weekday_daily.sum()) if not weekday_daily.empty else 0.0
        total_weekend_val = float(weekend_daily.sum()) if not weekend_daily.empty else 0.0
    
        cv_wd = (
            calc_stability(None, daily_avg_weekday, weekday_daily)[1]
            if daily_avg_weekday is not None and daily_avg_weekday > 0 else 0.0
        )
        cv_we = (
            calc_stability(None, daily_avg_weekend, weekend_daily)[1]
            if daily_avg_weekend is not None and daily_avg_weekend > 0 else 0.0
        )
    
        wd_stats = filtered_stats[filtered_stats["is_weekend"] == False]
        sum_true_wd = float(wd_stats["sum_true"].sum()) if not wd_stats.empty else 0.0
        sum_false_wd = float(wd_stats["sum_false"].sum()) if not wd_stats.empty else 0.0
        total_ratio_wd = sum_true_wd + sum_false_wd
        approval_rate_wd = (sum_true_wd / total_ratio_wd * 100) if total_ratio_wd > 0 else 0
        approval_rate_wd_str = f"{approval_rate_wd:.1f}%" if total_ratio_wd > 0 else "—"
    
        we_stats = filtered_stats[filtered_stats["is_weekend"] == True]
        sum_true_we = float(we_stats["sum_true"].sum()) if not we_stats.empty else 0.0
        sum_false_we = float(we_stats["sum_false"].sum()) if not we_stats.empty else 0.0
        total_ratio_we = sum_true_we + sum_false_we
        approval_rate_we = (sum_true_we / total_ratio_we * 100) if total_ratio_we > 0 else 0
        approval_rate_we_str = f"{approval_rate_we:.1f}%" if total_ratio_we > 0 else "—"
    
        col1, col2, col3, col4, col5 = st.columns([1, 1, 1, 1, 1.3])
    
        with col1:
            st.markdown(metric_group("Всього", [
                {"label": "Загальна кількість", "value": f"{total_value:,.0f}", "help": "Загальна кількість операцій"},
                {"label": "Будні", "value": f"{total_weekday_val:,.0f}", "help": "Сума за будні"},
                {"label": "Вихідні", "value": f"{total_weekend_val:,.0f}", "help": "Сума за вихідні"},
            ]), unsafe_allow_html=True)
    
        with col2:
            avg_weekday_str = f"{daily_avg_weekday:.0f}" if daily_avg_weekday is not None and not pd.isna(daily_avg_weekday) else "—"
            avg_weekend_str = f"{daily_avg_weekend:.0f}" if daily_avg_weekend is not None and not pd.isna(daily_avg_weekend) else "—"
            st.markdown(metric_group("Середнє", [
                {"label": "За день", "value": f"{daily_avg:.0f}", "help": "Сума / кількість днів з даними"},
                {"label": "Будні", "value": avg_weekday_str, "help": "Середнє у будні"},
                {"label": "Вихідні", "value": avg_weekend_str, "help": "Середнє у вихідні"},
            ]), unsafe_allow_html=True)
    
        with col3:
            st.markdown(metric_group("Стабільність (CV)", [
                {"label": "Загальна", "value": f"{cv:.1f}%" if cv > 0 else "—",
                 "color": cv_color(cv if cv > 0 else None), "help": "🟢 <15% 🟡 15-30% 🔴 >30%"},
                {"label": "Будні", "value": f"{cv_wd:.1f}%" if cv_wd > 0 else "—", "color": cv_color(cv_wd if cv_wd > 0 else None)},
                {"label": "Вихідні", "value": f"{cv_we:.1f}%" if cv_we > 0 else "—", "color": cv_color(cv_we if cv_we > 0 else None)},
            ]), unsafe_allow_html=True)
    
        with col4:
            st.markdown(metric_group("Коефіцієнт погоджень", [
                {"label": "Загальний", "value": approval_rate_str,
                 "color": approval_rate_color(approval_rate_val if approval_rate_available else None),
                 "help": f"🟢 ≥{APPROVAL_GOOD_THRESHOLD}% 🟡 {APPROVAL_WARN_THRESHOLD}-{APPROVAL_GOOD_THRESHOLD}% 🔴 <{APPROVAL_WARN_THRESHOLD}%"},
                {"label": "Будні", "value": approval_rate_wd_str, "color": approval_rate_color(approval_rate_wd if total_ratio_wd > 0 else None)},
                {"label": "Вихідні", "value": approval_rate_we_str, "color": approval_rate_color(approval_rate_we if total_ratio_we > 0 else None)},
            ]), unsafe_allow_html=True)
    
        with col5:
            peak_display = f"{peak:,.0f}" if peak > 0 else "—"
            if peak_date is not None: peak_display += f" ({peak_date.strftime('%d.%m')})"
            if busiest_weekday:
                day_ua = WEEKDAY_UA.get(busiest_weekday, busiest_weekday)
                wd_val = f"{day_ua} ({busiest_weekday_val:.0f}/д)"; wd_help = "День тижня з найвищим середнім"
            else: wd_val, wd_help = "—", None
            if busiest_op:
                display_name = busiest_op if len(busiest_op) <= 12 else busiest_op[:10] + "…"
                op_val = f"{display_name} ({busiest_op_val:,.0f})"; op_help = f"{busiest_op} — {busiest_op_val:,.0f}"
            else: op_val, op_help = "—", None
            comp_val = comparison_text.replace("  ", "<br>") if comparison_text != "—" else "—"
            st.markdown(metric_group("Піки, лідери й порівняння", [
                {"label": "Пік за день", "value": peak_display, "help": "Найбільша кількість за день"},
                {"label": "Пік / середнє", "value": f"{peak_avg_ratio:.2f}×", "help": "У скільки разів пік > середнє"},
                {"label": "Найактивніший день", "value": wd_val, "help": wd_help},
                {"label": "Найактивніша операція", "value": op_val, "help": op_help},
                {"label": "Порівняння", "value": comp_val,
                 "help": "Порівняння з попереднім місяцем та аналогічним місяцем минулого року (без фільтрів по днях)",
                 "allow_html": True},
            ]), unsafe_allow_html=True)
    
        st.divider()
        st.subheader("💡 Інсайти")
        insights = []
        if approval_rate_available:
            if approval_rate_val >= APPROVAL_GOOD_THRESHOLD: insights.append(f"🟢 Коефіцієнт погоджень **{approval_rate_str}** — вище {APPROVAL_GOOD_THRESHOLD}%.")
            elif approval_rate_val >= APPROVAL_WARN_THRESHOLD: insights.append(f"🟡 Коефіцієнт погоджень **{approval_rate_str}** — у середній зоні.")
            else: insights.append(f"🔴 Коефіцієнт погоджень **{approval_rate_str}** — нижче {APPROVAL_WARN_THRESHOLD}%.")
        else: insights.append("ℹ️ Коефіцієнт погоджень недоступний (немає TRUE/FALSE).")
        if not approval_by_op.empty and len(approval_by_op) > 1:
            best_row = approval_by_op.iloc[0]; worst_row = approval_by_op.iloc[-1]
            if best_row["operation"] != worst_row["operation"]:
                insights.append(f"🧩 Найкращий % — **{best_row['operation']}** ({best_row['approval_rate']:.1f}%), найгірший — **{worst_row['operation']}** ({worst_row['approval_rate']:.1f}%).")
        if cv > 0: insights.append(f"{cv_interp} (CV = {cv:.1f}%).")
        if busiest_weekday:
            day_ua = WEEKDAY_UA.get(busiest_weekday, busiest_weekday)
            insights.append(f"📅 Найбільше навантаження — **{day_ua}** ({busiest_weekday_val:.0f} оп/день).")
        if busiest_op: insights.append(f"📈 Найактивніша операція — **{busiest_op}** ({busiest_op_val:,.0f}).")
        if peak_avg_ratio >= 2: insights.append(f"⚠️ Пік у **{peak_avg_ratio:.1f}×** перевищує середнє.")
        if period_mode == "За місяцями" and comparison_text != "—": insights.append(f"🔄 Порівняння: {comparison_text}.")
        for i in insights: st.markdown(f"- {i}")
    
        st.divider()
        if period_mode != "За місяцями": st.info("📊 Прогнози доступні лише в режимі 'За місяцями' з одним обраним місяцем.")
        elif len(selected_months) != 1: st.info("📊 Прогнози доступні для одного обраного місяця.")
        else:
            st.caption("ℹ️ Прогнози рахуються на повному періоді, без урахування фільтрів по днях.")
            forecast_target_options = ["Тотал"] + all_ops
            forecast_target = st.selectbox("Прогнозувати для:", options=forecast_target_options, index=0,
                                            help="Прогноз для Тоталу або окремої операції.")
            stat_forecast, season_forecast = forecast_scenarios(df[df["operation"] == forecast_target], selected_months[0])
            if stat_forecast and stat_forecast.get("n_days", 0) < 3:
                st.warning(f"⚠️ Прогноз на основі лише {stat_forecast['n_days']} днів — орієнтовно.")
            if stat_forecast or season_forecast:
                st.subheader(f"📊 Прогнози на поточний місяць — {forecast_target}")
                if stat_forecast:
                    st.markdown("**📈 Статистичний прогноз**")
                    forecast_cards("Стат.", stat_forecast, help_base="факт + середнє × залишок",
                                    help_min="факт + (середнє − 0.5×σ) × залишок", help_max="факт + (середнє + 0.5×σ) × залишок")
                if season_forecast:
                    st.markdown("**📅 Сезонний прогноз**")
                    with st.expander("🔍 Деталі сезонного прогнозу"):
                        st.write(f"**Період:** {season_forecast['prev_period']}")
                        st.write(f"**Факт:** {season_forecast['fact']:,.0f}")
                        st.write(f"**Минулий рік:** {season_forecast['prev_fact_sum']:,.0f}")
                        st.write(f"**Коеф. сезонності:** {season_forecast['seasonality_factor']:.3f}")
                        st.write(f"**Загальний прогноз:** {season_forecast['base']:,.0f}")
                    forecast_cards("Сезон.", season_forecast, help_base="факт + залишок × коеф.",
                                    help_min="факт + 0.9 × прогноз", help_max="факт + 1.1 × прогноз")
            elif selected_months[0] != today.strftime("%Y-%m"):
                st.info("Поточний прогноз доступний лише для поточного місяця. Нижче можна перевірити точність прогнозів на історичних періодах.")
            else:
                st.info("Прогноз недоступний: немає фактичних даних за поточний місяць.")
    
            with st.expander("🎯 Перевірка точності прогнозів на історичних місяцях", expanded=False):
                backtest_data = backtest_forecasts(
                    df[df["operation"] == forecast_target],
                    lookback_months=12,
                    checkpoint_days=(5, 10, 15, 20, 25),
                )
                if backtest_data.empty:
                    st.info(
                        "Недостатньо завершених історичних місяців для перевірки прогнозів. "
                        "Для сезонного прогнозу також потрібні дані за відповідні місяці попереднього року."
                    )
                else:
                    backtest_summary = backtest_data.groupby("model", as_index=False).agg(
                        tests=("smape", "count"),
                        mae=("abs_error", "mean"),
                        smape=("smape", "mean"),
                        bias=("bias", "mean"),
                    )
                    backtest_summary = backtest_summary.rename(columns={
                        "model": "Модель", "tests": "Кількість перевірок",
                        "mae": "MAE", "smape": "sMAPE, %", "bias": "Середнє зміщення"
                    })
                    st.caption(
                        "Перевіряються до 12 останніх завершених місяців. Для кожного місяця "
                        "імітується прогноз станом на 5, 10, 15, 20 та 25 число; майбутні дані "
                        "цього місяця не використовуються. Точність залежить від повноти "
                        "історичних даних. Додатне зміщення означає завищення прогнозу."
                    )
                    st.dataframe(
                        backtest_summary.round({"MAE": 1, "sMAPE, %": 1, "Середнє зміщення": 1}),
                        use_container_width=True,
                        hide_index=True,
                        column_config={
                            "Модель": st.column_config.TextColumn(
                                "Модель",
                                help="Метод, за яким сформовано прогноз: статистичний або сезонний.",
                            ),
                            "Кількість перевірок": st.column_config.NumberColumn(
                                "Кількість перевірок",
                                help="Кількість фактичних прогнозів, які вдалося зіставити з результатом завершеного місяця. Для сезонної моделі їх може бути менше, якщо немає потрібних даних за минулий рік.",
                                format="%d",
                            ),
                            "MAE": st.column_config.NumberColumn(
                                "MAE",
                                help="Середня абсолютна помилка прогнозу в одиницях операцій: середнє значення |Прогноз − Факт| за всіма перевірками. Чим менше значення, тим точніший прогноз. Не показує напрямок помилки.",
                                format="%.1f",
                            ),
                            "sMAPE, %": st.column_config.NumberColumn(
                                "sMAPE, %",
                                help="Середня симетрична абсолютна відсоткова помилка: середнє значення 2 × |Прогноз − Факт| / (|Прогноз| + |Факт|) × 100%. 0% означає повний збіг; менше значення — краще. Показник дає змогу порівнювати помилки між місяцями з різними обсягами.",
                                format="%.1f%%",
                            ),
                            "Середнє зміщення": st.column_config.NumberColumn(
                                "Середнє зміщення",
                                help="Середнє значення (Прогноз − Факт) в одиницях операцій. Додатне число означає, що модель у середньому завищує прогноз; від'ємне — занижує. Значення ближче до нуля означає менше систематичне зміщення.",
                                format="%+.1f",
                            ),
                        },
                    )
                    checkpoint_summary = backtest_data.groupby(
                        ["model", "checkpoint_day"], as_index=False
                    ).agg(
                        tests=("smape", "count"),
                        mae=("abs_error", "mean"),
                        smape=("smape", "mean"),
                    ).rename(columns={
                        "model": "Модель", "checkpoint_day": "Прогноз на день",
                        "tests": "Кількість перевірок", "mae": "MAE", "smape": "sMAPE, %"
                    })
                    st.markdown("**Точність залежно від дня місяця**")
                    st.dataframe(
                        checkpoint_summary.round({"MAE": 1, "sMAPE, %": 1}),
                        use_container_width=True,
                        hide_index=True,
                        column_config={
                            "Модель": st.column_config.TextColumn(
                                "Модель",
                                help="Метод прогнозування, точність якого оцінюється на вибраній контрольній даті.",
                            ),
                            "Прогноз на день": st.column_config.NumberColumn(
                                "Прогноз на день",
                                help="День місяця, станом на який імітується прогноз. Для розрахунку модель використовує тільки дані до цього дня включно.",
                                format="%d",
                            ),
                            "Кількість перевірок": st.column_config.NumberColumn(
                                "Кількість перевірок",
                                help="Кількість місяців, для яких модель змогла побудувати прогноз на цю контрольну дату та зіставити його з фактом.",
                                format="%d",
                            ),
                            "MAE": st.column_config.NumberColumn(
                                "MAE",
                                help="Середня абсолютна помилка в одиницях операцій: середнє значення |Прогноз − Факт| для цієї контрольної дати. Менше — точніше.",
                                format="%.1f",
                            ),
                            "sMAPE, %": st.column_config.NumberColumn(
                                "sMAPE, %",
                                help="Середня симетрична абсолютна відсоткова помилка для цієї контрольної дати: 2 × |Прогноз − Факт| / (|Прогноз| + |Факт|) × 100%, усереднена за перевіреними місяцями. Менше — точніше.",
                                format="%.1f%%",
                            ),
                        },
                    )
                    with st.expander("Детальні результати перевірок"):
                        details = backtest_data.rename(columns={
                            "month": "Місяць", "checkpoint_day": "День прогнозу",
                            "model": "Модель", "forecast": "Прогноз", "actual": "Факт",
                            "abs_error": "Абсолютна помилка", "smape": "sMAPE, %", "bias": "Зміщення"
                        })
                        details = details.round(1)
                        st.dataframe(
                            details,
                            use_container_width=True,
                            hide_index=True,
                            column_config={
                                "Місяць": st.column_config.TextColumn(
                                    "Місяць",
                                    help="Завершений історичний місяць, на якому перевірявся прогноз.",
                                ),
                                "День прогнозу": st.column_config.NumberColumn(
                                    "День прогнозу",
                                    help="Контрольний день місяця. Прогноз побудовано так, ніби на той момент були доступні лише дані до цього дня включно.",
                                    format="%d",
                                ),
                                "Модель": st.column_config.TextColumn(
                                    "Модель",
                                    help="Статистичний або сезонний алгоритм, який сформував прогноз.",
                                ),
                                "Прогноз": st.column_config.NumberColumn(
                                    "Прогноз",
                                    help="Очікувана загальна кількість операцій за весь місяць, розрахована на контрольну дату.",
                                    format="%.1f",
                                ),
                                "Факт": st.column_config.NumberColumn(
                                    "Факт",
                                    help="Фактична загальна кількість операцій за завершений місяць. Використовується лише для оцінки помилки після формування прогнозу.",
                                    format="%.1f",
                                ),
                                "Абсолютна помилка": st.column_config.NumberColumn(
                                    "Абсолютна помилка",
                                    help="Модуль різниці між прогнозом і фактом: |Прогноз − Факт|. Показує величину помилки без її напряму, в одиницях операцій.",
                                    format="%.1f",
                                ),
                                "sMAPE, %": st.column_config.NumberColumn(
                                    "sMAPE, %",
                                    help="Симетрична відносна помилка для конкретної перевірки: 2 × |Прогноз − Факт| / (|Прогноз| + |Факт|) × 100%. 0% — повний збіг; менше — краще.",
                                    format="%.1f%%",
                                ),
                                "Зміщення": st.column_config.NumberColumn(
                                    "Зміщення",
                                    help="Різниця Прогноз − Факт. Додатне значення — прогноз завищений; від'ємне — занижений. На відміну від абсолютної помилки, показує напрямок відхилення.",
                                    format="%+.1f",
                                ),
                            },
                        )
    
        st.divider()
        st.subheader("📈 Динаміка за період")
        daily = (
            daily_metrics[["date", "value", "sum_true", "sum_false"]]
            .copy()
            .sort_values("date")
            .reset_index(drop=True)
        )
    
        # Reuse the already-built (month, operation) lookup instead of another DataFrame groupby.
        monthly_lookup_agg = {}
        for (month_key, operation_key), month_value in _monthly_lookup_full.items():
            if operation_mode == "Тотал":
                include_operation = operation_key == "Тотал"
            else:
                include_operation = operation_key in selected_operations
            if include_operation:
                monthly_lookup_agg[month_key] = monthly_lookup_agg.get(month_key, 0.0) + float(month_value)
    
        daily["month_key"] = daily["date"].dt.strftime("%Y-%m")
        daily["month_total"] = daily["month_key"].map(monthly_lookup_agg).fillna(0)
        daily["pct_of_month"] = np.where(daily["month_total"] > 0, daily["value"] / daily["month_total"] * 100, np.nan)
        daily["pct_true_day"] = np.where(daily["value"] > 0, daily["sum_true"] / daily["value"] * 100, np.nan)
        daily["pct_false_day"] = np.where(daily["value"] > 0, daily["sum_false"] / daily["value"] * 100, np.nan)
    
        max_total = float(daily["value"].max()) if not daily.empty else 0
        y_max = max_total * 1.18 if max_total > 0 else 10
        label_threshold = max(2.0, max_total * 0.04)
    
        false_inside, true_inside = [], []
        for _, r in daily.iterrows():
            false_inside.append(f"<b>{r['sum_false']:.0f}</b><br>{r['pct_false_day']:.0f}%"
                                if r["sum_false"] >= label_threshold and pd.notna(r["pct_false_day"])
                                else (f"<b>{r['sum_false']:.0f}</b>" if r["sum_false"] >= label_threshold else ""))
            true_inside.append(f"<b>{r['sum_true']:.0f}</b><br>{r['pct_true_day']:.0f}%"
                               if r["sum_true"] >= label_threshold and pd.notna(r["pct_true_day"])
                               else (f"<b>{r['sum_true']:.0f}</b>" if r["sum_true"] >= label_threshold else ""))
    
        fig_overview = go.Figure()
        fig_overview.add_trace(go.Bar(x=daily["date"], y=daily["sum_false"], name="Відхилено (FALSE)",
            marker_color=KPO_RED, text=false_inside, textposition="inside", insidetextanchor="middle",
            textfont=dict(size=14, color="#ffffff", family="Inter, sans-serif"),
            hovertemplate="Відхилено: %{y:.0f}<br>Частка: %{customdata:.0f}%<extra></extra>",
            customdata=daily["pct_false_day"].fillna(0).values, cliponaxis=False))
        fig_overview.add_trace(go.Bar(x=daily["date"], y=daily["sum_true"], name="Погоджено (TRUE)",
            marker_color=KPO_GREEN, text=true_inside, textposition="inside", insidetextanchor="middle",
            textfont=dict(size=14, color="#ffffff", family="Inter, sans-serif"),
            hovertemplate="Погоджено: %{y:.0f}<br>Частка: %{customdata:.0f}%<extra></extra>",
            customdata=daily["pct_true_day"].fillna(0).values, cliponaxis=False))
        total_labels = [f"{r['value']:.0f}<br>{r['pct_of_month']:.1f}%" if pd.notna(r["pct_of_month"]) else f"{r['value']:.0f}"
                        for _, r in daily.iterrows()]
        fig_overview.add_trace(go.Scatter(x=daily["date"], y=daily["value"], mode="text", text=total_labels,
            textposition="top center", textfont=dict(size=12, color="#e6edf3", family="Inter, sans-serif"),
            showlegend=False, hoverinfo="skip"))
    
        small_annotations = []
        for _, r in daily.iterrows():
            if 0 < r["sum_false"] < label_threshold:
                txt = f"{r['sum_false']:.0f} ({r['pct_false_day']:.0f}%)" if pd.notna(r["pct_false_day"]) else f"{r['sum_false']:.0f}"
                small_annotations.append(dict(x=r["date"], y=r["sum_false"] / 2, text=txt, showarrow=False,
                    xshift=-18, xanchor="right", font=dict(size=11, color=KPO_RED), bgcolor=KPO_BG,
                    bordercolor=KPO_RED, borderwidth=1, borderpad=2))
            if 0 < r["sum_true"] < label_threshold:
                txt = f"{r['sum_true']:.0f} ({r['pct_true_day']:.0f}%)" if pd.notna(r["pct_true_day"]) else f"{r['sum_true']:.0f}"
                small_annotations.append(dict(x=r["date"], y=r["sum_false"] + r["sum_true"] / 2, text=txt, showarrow=False,
                    xshift=18, xanchor="left", font=dict(size=11, color=KPO_GREEN), bgcolor=KPO_BG,
                    bordercolor=KPO_GREEN, borderwidth=1, borderpad=2))
    
        fig_overview.update_layout(barmode="stack", height=420, margin=dict(l=10, r=10, t=30, b=10),
            bargap=0.35, legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            hovermode="x unified", annotations=small_annotations)
        fig_overview.update_xaxes(tickformat="%d.%m", title_text="Дата")
        fig_overview.update_yaxes(title_text="Кількість", range=[0, y_max])
        st.plotly_chart(fig_overview, use_container_width=True)
    
    
