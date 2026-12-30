"""Dynamics Streamlit tab renderer."""

from ui.pages.context import PageContext


def render(context: PageContext) -> None:
    """Render this tab using the shared, per-rerun application context."""
    context.bind(globals())

    # ============================================================
    # TAB 2: ДИНАМІКА
    # ============================================================
    with tab2:
        st.subheader("📈 Детальна динаміка")
    
        if compare_prev_year and _prev_year_available:
            with st.expander("❓ Що означають показники подібності до минулого року? (натисніть для пояснення)", expanded=False):
                st.markdown(
                    "- **Індекс подібності (%)** — зведений бал від `0%` до `100%`: `60%` ваги має **подібність ритму/форми** "
                    "(чи повторюються злети й падіння) та `40%` — **близькість числових значень**.\n"
                    "- **Кореляція форми (`r`)** — від `-1.00` до `+1.00`. Значення ближче до `+1.00` означає, що лінії рухаються "
                    "синхронно, навіть якщо цього року обсяг вищий або нижчий.\n"
                    "- **Сер. різниця (`sMAPE`, %)** — середня відносна розбіжність між поточним і торішнім значенням у спільних "
                    "точках (`0%` = повний збіг чисел; менше = ближчі обсяги).\n"
                    "- **Сумарно** — сукупна відносна дельта обсягу за спільний період (поточне vs торішнє)."
                )
    
        prev_year_range = None
        prev_year_months = None
        prev_label = None
        if compare_prev_year and _prev_year_available:
            if period_mode == "За місяцями" and selected_months:
                prev_year_months = {str(pd.Period(month) - 12) for month in selected_months}
                first_prev = min(pd.Period(month) for month in prev_year_months)
                last_prev = max(pd.Period(month) for month in prev_year_months)
                prev_year_range = (first_prev.start_time.normalize(), last_prev.end_time.normalize())
                prev_year_values = sorted({pd.Period(month).year for month in prev_year_months})
                prev_label = (
                    str(prev_year_values[0]) if len(prev_year_values) == 1
                    else f"{prev_year_values[0]}–{prev_year_values[-1]}"
                )
            elif custom_range is not None:
                prev_year_range = (custom_range[0] - yoy_day_shift,
                                    custom_range[1] - yoy_day_shift)
                prev_label = str(prev_year_range[0].year)
    
        anomalies = detect_anomalies(filtered, window=14, threshold=3.0)
    
        if operation_mode == "Тотал":
            daily = filtered.groupby("date")["value"].sum().reset_index()
            daily["operation"] = "Тотал"
            daily = _add_pct_of_month(daily, _monthly_lookup_full)
            fig_daily_detailed = px.line(daily, x="date", y="value", markers=True, text="label",
                                          labels={"date": "Дата", "value": "Кількість"}, title="Щоденна динаміка")
            _style_line_traces(fig_daily_detailed, font_size=11, font_color=KPO_TEXT, show_text=True)
            fig_daily_detailed.update_xaxes(tickformat="%d.%m", title_text="Дата")
    
            if smooth_enabled:
                daily["value_smooth"] = daily["value"].rolling(window=smooth_window, min_periods=1, center=True).mean()
                fig_daily_detailed.add_scatter(x=daily["date"], y=daily["value_smooth"], mode="lines",
                    name=f"Ковзне середнє ({smooth_window} дн.)", line=dict(color=KPO_AMBER, width=3))
    
            if not anomalies.empty:
                anomaly_points = anomalies[anomalies["is_anomaly"]]
                if not anomaly_points.empty:
                    fig_daily_detailed.add_scatter(x=anomaly_points["date"], y=anomaly_points["value"],
                        mode="markers", marker=dict(color=KPO_RED, size=10, symbol="x"), name="Аномалія")
        else:
            plot_df = _add_pct_of_month(filtered, _monthly_lookup_full)
            fig_daily_detailed = px.line(plot_df, x="date", y="value", color="operation", markers=True, text="label",
                                          labels={"date": "Дата", "value": "Кількість", "operation": "Операція"},
                                          title="Динаміка вибраних операцій")
            _style_line_traces(fig_daily_detailed, font_size=10, show_text=True)
            fig_daily_detailed.update_xaxes(tickformat="%d.%m", title_text="Дата")
    
        if operation_mode == "Тотал":
            _empty_dates = [
                date_value for date_value in _selected_period_dates
                if date_value not in _dates_with_data_before_day_filters
            ]
            if _empty_dates:
                fig_daily_detailed.add_scatter(x=_empty_dates, y=[0] * len(_empty_dates), mode="markers",
                    marker=dict(color=KPO_TEXT_MUTED, size=10, symbol="circle-open", line=dict(width=2)),
                    name="Порожній день (немає даних)", hovertemplate="%{x|%d.%m}: немає даних<extra></extra>")
    
        prev_year_daily_df = pd.DataFrame()
        if prev_year_range is not None:
            _op_filter = ["Тотал"] if operation_mode == "Тотал" else selected_operations
            _prev_year_mask = (
                df["operation"].isin(_op_filter)
                & (df["date"] >= prev_year_range[0])
                & (df["date"] <= prev_year_range[1])
            )
            if prev_year_months is not None:
                _prev_year_mask &= df["month"].isin(prev_year_months)
            prev_year_daily_df = with_data(df[_prev_year_mask]).copy()
    
        if prev_year_range is not None and not prev_year_daily_df.empty:
            if operation_mode == "Тотал":
                prev_daily = prev_year_daily_df.groupby("date")["value"].sum().reset_index().sort_values("date")
                prev_daily["date_shifted"] = prev_daily["date"] + yoy_day_shift
                fig_daily_detailed.add_scatter(
                    x=prev_daily["date_shifted"], y=prev_daily["value"],
                    mode="lines+markers", name=f"Торік ({prev_label})",
                    line=dict(color=KPO_BLUE, width=2, dash="dash"), opacity=0.5,
                    marker=dict(size=6, opacity=0.5),
                )
            else:
                prev_ops_daily = (
                    prev_year_daily_df.groupby(["operation", "date"], as_index=False)["value"]
                    .sum()
                    .sort_values("date")
                )
                prev_ops_daily["date_shifted"] = prev_ops_daily["date"] + yoy_day_shift
                for op_name, grp in prev_ops_daily.groupby("operation"):
                    fig_daily_detailed.add_scatter(
                        x=grp["date_shifted"], y=grp["value"],
                        mode="lines", name=f"{op_name} · торік ({prev_label})",
                        line=dict(width=1.8, dash="dash"), opacity=0.55,
                    )
    
        fig_daily_detailed.update_layout(height=440, hovermode="x unified", margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig_daily_detailed, use_container_width=True)
    
        if prev_year_range is not None:
            if operation_mode == "Тотал":
                cur_s = filtered.groupby("date")["value"].sum()
                prev_s = prev_year_daily_df.groupby("date")["value"].sum() if not prev_year_daily_df.empty else pd.Series(dtype=float)
                sim_daily = calc_yoy_similarity(
                    cur_s, prev_s,
                    key_mode="date" if yoy_compare_mode == "За днями тижня" else "mm-dd",
                )
                render_similarity_block("Подібність щоденної динаміки до минулого року", sim_daily, f"Тотал vs {prev_label}")
            else:
                for op_name in selected_operations:
                    cur_op_s = filtered[filtered["operation"] == op_name].groupby("date")["value"].sum()
                    prev_op_sub = prev_year_daily_df[prev_year_daily_df["operation"] == op_name] if not prev_year_daily_df.empty else pd.DataFrame()
                    prev_op_s = prev_op_sub.groupby("date")["value"].sum() if not prev_op_sub.empty else pd.Series(dtype=float)
                    sim_op = calc_yoy_similarity(
                        cur_op_s, prev_op_s,
                        key_mode="date" if yoy_compare_mode == "За днями тижня" else "mm-dd",
                    )
                    render_similarity_block(f"Подібність щоденної динаміки · {op_name}", sim_op, f"vs {prev_label}")
    
        st.subheader("📊 Порівняння по роках (YoY)")
        if operation_mode == "Тотал":
            yoy_data = with_data(df[df["operation"] == "Тотал"]).copy()
            yoy_data = yoy_data[yoy_data["year"].isin(selected_years if selected_years else sorted(df["year"].unique()))]
            yoy_monthly = yoy_data.groupby(["year", "month"])["value"].sum().reset_index()
            yoy_monthly["month_num"] = yoy_monthly["month"].apply(lambda x: pd.Period(x).month)
            yoy_monthly["month_label"] = yoy_monthly["month"].apply(lambda x: pd.Period(x).strftime("%b"))
    
            prev_yoy_monthly = None
            latest_year = int(yoy_monthly["year"].max()) if not yoy_monthly.empty else None
            if compare_prev_year and latest_year is not None:
                prev_df = with_data(df[(df["operation"] == "Тотал") & (df["year"] == latest_year - 1)]).copy()
                if not prev_df.empty:
                    prev_yoy_monthly = prev_df.groupby("month")["value"].sum().reset_index()
                    prev_yoy_monthly["month_num"] = prev_yoy_monthly["month"].apply(lambda x: pd.Period(x).month)
                    prev_yoy_monthly["month_label"] = prev_yoy_monthly["month"].apply(lambda x: pd.Period(x).strftime("%b"))
                    prev_yoy_monthly["year"] = latest_year - 1
    
            axis_frames = [yoy_monthly] + ([prev_yoy_monthly] if prev_yoy_monthly is not None else [])
            all_monthly = pd.concat(axis_frames, ignore_index=True).sort_values(["year", "month_num"])
            month_axis_order = all_monthly.drop_duplicates("month_num").sort_values("month_num")["month_label"].tolist()
    
            yoy_monthly = yoy_monthly.sort_values(["year", "month_num"])
            fig_yoy = px.line(yoy_monthly, x="month_label", y="value", color="year", markers=True,
                              labels={"month_label": "Місяць", "value": "Кількість", "year": "Рік"},
                              title="Порівняння місячних сум по роках",
                              category_orders={"month_label": month_axis_order})
    
            if prev_yoy_monthly is not None:
                prev_yoy_monthly = prev_yoy_monthly.sort_values("month_num")
                fig_yoy.add_scatter(x=prev_yoy_monthly["month_label"], y=prev_yoy_monthly["value"],
                    mode="lines+markers", name=f"Торік ({latest_year - 1}), весь рік",
                    line=dict(color=KPO_BLUE, width=2, dash="dash"), opacity=0.6,
                    marker=dict(size=6, opacity=0.6))
    
            fig_yoy.update_layout(height=380, margin=dict(l=10, r=10, t=20, b=10))
            st.plotly_chart(fig_yoy, use_container_width=True)
    
            if compare_prev_year and prev_yoy_monthly is not None and latest_year is not None:
                cur_yoy_s = yoy_monthly[yoy_monthly["year"] == latest_year].set_index("month_num")["value"]
                prev_yoy_s = prev_yoy_monthly.set_index("month_num")["value"]
                sim_yoy = calc_yoy_similarity(cur_yoy_s, prev_yoy_s, min_points=3, key_mode="month_num")
                render_similarity_block("Подібність по роках (YoY)", sim_yoy, f"{latest_year} vs {latest_year - 1}")
        else:
            yoy_ops_data = with_data(
                df[df["operation"].isin(selected_operations) & df["year"].isin(selected_years if selected_years else sorted(df["year"].unique()))]
            ).copy()
            yoy_ops_monthly = yoy_ops_data.groupby(["operation", "year", "month"])["value"].sum().reset_index()
            yoy_ops_monthly["month_num"] = yoy_ops_monthly["month"].apply(lambda x: pd.Period(x).month)
            yoy_ops_monthly["month_label"] = yoy_ops_monthly["month"].apply(lambda x: pd.Period(x).strftime("%b"))
            month_axis_order = yoy_ops_monthly.drop_duplicates("month_num").sort_values("month_num")["month_label"].tolist()
            yoy_ops_monthly["series_label"] = yoy_ops_monthly["operation"] + " (" + yoy_ops_monthly["year"].astype(str) + ")"
    
            prev_ops_yoy = pd.DataFrame()
            if compare_prev_year and not yoy_ops_monthly.empty:
                prev_years = sorted({y - 1 for y in yoy_ops_monthly["year"].unique()})
                prev_ops_yoy = with_data(
                    df[df["operation"].isin(selected_operations) & df["year"].isin(prev_years)]
                ).copy()
                if not prev_ops_yoy.empty:
                    prev_ops_yoy = prev_ops_yoy.groupby(["operation", "year", "month"])["value"].sum().reset_index()
                    prev_ops_yoy["month_num"] = prev_ops_yoy["month"].apply(lambda x: pd.Period(x).month)
                    prev_ops_yoy["month_label"] = prev_ops_yoy["month"].apply(lambda x: pd.Period(x).strftime("%b"))
    
            fig_yoy_ops = px.line(
                yoy_ops_monthly.sort_values(["series_label", "month_num"]),
                x="month_label", y="value", color="series_label", markers=True,
                labels={"month_label": "Місяць", "value": "Кількість", "series_label": "Операція (Рік)"},
                title="Порівняння місячних сум по роках (вибрані операції)",
                category_orders={"month_label": month_axis_order},
            )
            if compare_prev_year and not prev_ops_yoy.empty:
                for (op_name, yr), grp in prev_ops_yoy.groupby(["operation", "year"]):
                    grp_s = grp.sort_values("month_num")
                    fig_yoy_ops.add_scatter(
                        x=grp_s["month_label"], y=grp_s["value"],
                        mode="lines+markers", name=f"{op_name} · торік ({yr})",
                        line=dict(width=1.8, dash="dash"), opacity=0.55, marker=dict(size=5, opacity=0.55),
                    )
            fig_yoy_ops.update_layout(height=380, margin=dict(l=10, r=10, t=20, b=10))
            st.plotly_chart(fig_yoy_ops, use_container_width=True)
    
            if compare_prev_year and not prev_ops_yoy.empty:
                for op_name in selected_operations:
                    op_cur_sub = yoy_ops_monthly[yoy_ops_monthly["operation"] == op_name]
                    if op_cur_sub.empty: continue
                    yr_cur = int(op_cur_sub["year"].max())
                    cur_op_m = op_cur_sub[op_cur_sub["year"] == yr_cur].set_index("month_num")["value"]
                    prev_op_m_sub = prev_ops_yoy[(prev_ops_yoy["operation"] == op_name) & (prev_ops_yoy["year"] == yr_cur - 1)]
                    prev_op_m = prev_op_m_sub.set_index("month_num")["value"] if not prev_op_m_sub.empty else pd.Series(dtype=float)
                    sim_op_yoy = calc_yoy_similarity(cur_op_m, prev_op_m, min_points=3, key_mode="month_num")
                    render_similarity_block(f"Подібність по роках (YoY) · {op_name}", sim_op_yoy, f"{yr_cur} vs {yr_cur - 1}")
    
        st.subheader("📈 Накопичувальна сума за період")
        if operation_mode == "Тотал":
            cumsum = filtered.groupby("date")["value"].sum().sort_index().cumsum().reset_index()
            cumsum.columns = ["date", "cumulative"]
            fig_cum = px.line(cumsum, x="date", y="cumulative", markers=True,
                              labels={"date": "Дата", "cumulative": "Накопичена кількість"},
                              title="Накопичувальна сума (Тотал)")
            prev_cum = pd.DataFrame()
            if prev_year_range is not None and not prev_year_daily_df.empty:
                prev_cum = prev_year_daily_df.groupby("date")["value"].sum().sort_index().cumsum().reset_index()
                prev_cum.columns = ["date", "cumulative"]
                prev_cum["date_shifted"] = prev_cum["date"] + yoy_day_shift
                fig_cum.add_scatter(x=prev_cum["date_shifted"], y=prev_cum["cumulative"],
                    mode="lines+markers", name=f"Торік ({prev_label})",
                    line=dict(color=KPO_BLUE, width=2, dash="dash"), opacity=0.5,
                    marker=dict(size=6, opacity=0.5))
            fig_cum.update_xaxes(tickformat="%d.%m", title_text="Дата")
            fig_cum.update_layout(height=380, margin=dict(l=10, r=10, t=20, b=10))
            st.plotly_chart(fig_cum, use_container_width=True)
    
            if prev_year_range is not None:
                cur_cum_s = cumsum.set_index("date")["cumulative"]
                prev_cum_s = prev_cum.set_index("date")["cumulative"] if not prev_cum.empty else pd.Series(dtype=float)
                sim_cum = calc_yoy_similarity(
                    cur_cum_s, prev_cum_s,
                    key_mode="date" if yoy_compare_mode == "За днями тижня" else "mm-dd",
                )
                render_similarity_block("Подібність накопичувальної суми до минулого року", sim_cum, f"Тотал vs {prev_label}")
        else:
            cumsum_df = (filtered[filtered["operation"] != "Тотал"].sort_values("date")
                         .groupby(["operation", "date"], as_index=False)["value"].sum())
            cumsum_df["cumulative"] = cumsum_df.groupby("operation")["value"].cumsum()
            fig_cum = px.line(cumsum_df, x="date", y="cumulative", color="operation", markers=True,
                              labels={"date": "Дата", "cumulative": "Накопичена кількість", "operation": "Операція"},
                              title="Накопичувальна сума по операціях")
            prev_cum_ops = pd.DataFrame()
            if prev_year_range is not None and not prev_year_daily_df.empty:
                prev_cum_ops = (
                    prev_year_daily_df.sort_values("date")
                    .groupby(["operation", "date"], as_index=False)["value"]
                    .sum()
                )
                prev_cum_ops["cumulative"] = prev_cum_ops.groupby("operation")["value"].cumsum()
                prev_cum_ops["date_shifted"] = prev_cum_ops["date"] + yoy_day_shift
                for op_name, grp in prev_cum_ops.groupby("operation"):
                    fig_cum.add_scatter(
                        x=grp["date_shifted"], y=grp["cumulative"],
                        mode="lines", name=f"{op_name} · торік ({prev_label})",
                        line=dict(width=1.8, dash="dash"), opacity=0.55,
                    )
            fig_cum.update_xaxes(tickformat="%d.%m", title_text="Дата")
            fig_cum.update_layout(height=380, margin=dict(l=10, r=10, t=20, b=10))
            st.plotly_chart(fig_cum, use_container_width=True)
    
            if prev_year_range is not None:
                for op_name in selected_operations:
                    cur_op_c = cumsum_df[cumsum_df["operation"] == op_name].set_index("date")["cumulative"]
                    prev_op_c_sub = prev_cum_ops[prev_cum_ops["operation"] == op_name] if not prev_cum_ops.empty else pd.DataFrame()
                    prev_op_c = prev_op_c_sub.set_index("date")["cumulative"] if not prev_op_c_sub.empty else pd.Series(dtype=float)
                    sim_op_cum = calc_yoy_similarity(
                        cur_op_c, prev_op_c,
                        key_mode="date" if yoy_compare_mode == "За днями тижня" else "mm-dd",
                    )
                    render_similarity_block(f"Подібність накопичувальної суми · {op_name}", sim_op_cum, f"vs {prev_label}")
    
        st.subheader("🔍 Аномальні дні")
        if not anomalies.empty:
            anomaly_points = anomalies[anomalies["is_anomaly"]]
            if not anomaly_points.empty:
                ap = anomaly_points.copy()
                ap["date_str"] = ap["date"].dt.strftime("%d.%m.%Y")
                ap["deviation"] = ((ap["value"] - ap["rolling_median"]) / ap["rolling_median"] * 100).round(1)
                ap["type"] = ap["deviation"].apply(lambda x: "🔴 Високий" if x > 10 else "🔵 Низький" if x < -10 else "🟡 Помірний")
                ap = ap.sort_values("date", ascending=False)
                st.dataframe(ap[["date_str", "value", "rolling_median", "deviation", "type", "z_score"]],
                    column_config={"date_str": "Дата", "value": "Значення", "rolling_median": "Медіана (14 днів)",
                                   "deviation": "Відхилення, %", "type": "Тип",
                                   "z_score": st.column_config.NumberColumn("Z-score (MAD)", help="Кількість MAD від медіани")},
                    use_container_width=True, hide_index=True)
            else: st.info("Аномальних днів не виявлено.")
    
            if not anomaly_points.empty:
                with st.expander("🔎 Деталізація аномального дня за операціями", expanded=False):
                    anomaly_dates = sorted(anomaly_points["date"].dropna().unique(), reverse=True)
                    selected_anomaly_date = st.selectbox(
                        "Оберіть день для деталізації",
                        options=anomaly_dates,
                        format_func=lambda value: pd.Timestamp(value).strftime("%d.%m.%Y"),
                        key="anomaly_detail_date",
                    )
                    anomaly_operation_data = period_ops
                    if operation_mode != "Тотал":
                        anomaly_operation_data = anomaly_operation_data[
                            anomaly_operation_data["operation"].isin(selected_operations)
                        ]
                    anomaly_detail = explain_anomaly_operations(
                        anomaly_operation_data, selected_anomaly_date, window_days=14
                    )
                    if anomaly_detail.empty:
                        st.info("Недостатньо даних по окремих операціях для пояснення цього відхилення.")
                    else:
                        st.caption(
                            "Типовий рівень — медіана значень цієї операції за інші доступні дні "
                            "в межах ±14 календарних днів. Це статистичний внесок, а не доведена причина."
                        )
                        display_detail = anomaly_detail.rename(columns={
                            "operation": "Операція",
                            "actual": "Факт",
                            "baseline": "Типовий рівень",
                            "delta": "Відхилення",
                            "delta_pct": "Відхилення, %",
                            "baseline_n": "Днів в базі",
                            "abs_contribution_pct": "Частка абсолютного відхилення, %",
                        })
                        display_detail = display_detail[[
                            "Операція", "Факт", "Типовий рівень", "Відхилення",
                            "Відхилення, %", "Днів в базі", "Частка абсолютного відхилення, %"
                        ]]
                        st.dataframe(display_detail, use_container_width=True, hide_index=True)
        else: st.info("Недостатньо даних для виявлення аномалій.")

        st.subheader("📉 Відхилення коефіцієнта погоджень")
        approval_anomalies = detect_approval_anomalies(
            filtered, window=14, threshold=3.0, min_decisions=20
        )
        if approval_anomalies.empty:
            st.info(
                "Недостатньо днів із даними або рішень для надійного аналізу "
                "коефіцієнта погоджень."
            )
        else:
            approval_points = approval_anomalies[
                approval_anomalies["is_anomaly"]
            ].copy()
            if approval_points.empty:
                st.info("Нетипових змін коефіцієнта погоджень не виявлено.")
            else:
                approval_points["date_str"] = approval_points["date"].dt.strftime(
                    "%d.%m.%Y"
                )
                approval_points["delta_pp"] = (
                    approval_points["approval_rate"]
                    - approval_points["rolling_median"]
                ).round(2)
                approval_points = approval_points.sort_values(
                    "date", ascending=False
                )
                st.caption(
                    "Порівняння з локальною медіаною коефіцієнта погоджень. "
                    "Враховуються лише дні щонайменше з 20 рішеннями. "
                    "Це статистичний сигнал, а не встановлена причина."
                )
                st.dataframe(
                    approval_points[
                        [
                            "date_str",
                            "approval_rate",
                            "rolling_median",
                            "delta_pp",
                            "decisions",
                            "z_score",
                        ]
                    ].rename(
                        columns={
                            "date_str": "Дата",
                            "approval_rate": "Погодження, %",
                            "rolling_median": "Типовий рівень, %",
                            "delta_pp": "Відхилення, в.п.",
                            "decisions": "Рішень",
                            "z_score": "Z-score (MAD)",
                        }
                    ),
                    column_config={
                        "Дата": st.column_config.TextColumn(
                            "Дата",
                            help="Календарна дата, для якої виявлено нетипове значення коефіцієнта погоджень.",
                        ),
                        "Погодження, %": st.column_config.NumberColumn(
                            "Погодження, %",
                            help="Фактична частка погоджених рішень за день: погоджені / усі рішення × 100%.",
                            format="%.2f%%",
                        ),
                        "Типовий рівень, %": st.column_config.NumberColumn(
                            "Типовий рівень, %",
                            help="Локальна медіана коефіцієнта погоджень за сусідні дні. Використовується як базовий рівень для порівняння.",
                            format="%.2f%%",
                        ),
                        "Відхилення, в.п.": st.column_config.NumberColumn(
                            "Відхилення, в.п.",
                            help="Різниця між фактичним і типовим рівнем у відсоткових пунктах. Наприклад, 80% − 90% = −10 в.п.",
                            format="%+.2f",
                        ),
                        "Рішень": st.column_config.NumberColumn(
                            "Рішень",
                            help="Загальна кількість рішень за день: погоджені + відхилені. Дні менш ніж із 20 рішеннями не враховуються в цьому аналізі.",
                            format="%d",
                        ),
                        "Z-score (MAD)": st.column_config.NumberColumn(
                            "Z-score (MAD)",
                            help="Наскільки фактичний коефіцієнт віддалений від локальної медіани з урахуванням MAD — медіанного абсолютного відхилення. Чим більше абсолютне значення, тим нетиповіше спостереження; поріг виявлення — 3.",
                            format="%+.2f",
                        ),
                    },
                    use_container_width=True,
                    hide_index=True,
                )
