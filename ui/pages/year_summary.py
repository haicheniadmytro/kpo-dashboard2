"""Year Summary Streamlit tab renderer."""

from ui.pages.context import PageContext


def render(context: PageContext) -> None:
    """Render this tab using the shared, per-rerun application context."""
    context.bind(globals())

    # ============================================================
    # TAB 6: ПІДСУМКИ РОКУ
    # ============================================================
    if _year_summary_selected is not None:
        with tab6:
            summary_year = _year_summary_selected
            year_data = with_data(df[
                (df["year"] == summary_year)
                & (df["operation"] == "Тотал")
                & (df["date"] <= today)
            ]).copy()
    
            st.subheader(f"📅 Підсумки {summary_year} року")
            if year_data.empty:
                st.info(f"За {summary_year} рік немає внесених даних.")
            else:
                year_data = year_data.sort_values("date")
                last_year_data_date = year_data["date"].max()
                year_total_value = float(year_data["value"].sum())
                year_approved = float(year_data["sum_true"].sum())
                year_rejected = float(year_data["sum_false"].sum())
                year_decisions = year_approved + year_rejected
                year_approval_rate = year_approved / year_decisions * 100 if year_decisions > 0 else None
                year_daily = year_data.groupby("date", as_index=False)["value"].sum()
                year_days_count = int(year_daily["date"].nunique())
                year_daily_avg = float(year_daily["value"].mean()) if not year_daily.empty else 0.0
    
                st.caption(
                    f"Період: 01.01.{summary_year} – {last_year_data_date.strftime('%d.%m.%Y')} · "
                    f"Дані актуальні станом на {last_year_data_date.strftime('%d.%m.%Y')}"
                )
    
                # Порівняння з попереднім роком за такий самий календарний період.
                prev_year = summary_year - 1
                prev_end = min(
                    pd.Timestamp(year=prev_year, month=12, day=31),
                    last_year_data_date - pd.DateOffset(years=1),
                )
                prev_start = pd.Timestamp(year=prev_year, month=1, day=1)
                prev_year_data = with_data(df[
                    (df["year"] == prev_year)
                    & (df["operation"] == "Тотал")
                    & (df["date"] >= prev_start)
                    & (df["date"] <= prev_end)
                ]).copy()
    
                prev_total_value = float(prev_year_data["value"].sum()) if not prev_year_data.empty else None
                prev_approved = float(prev_year_data["sum_true"].sum()) if not prev_year_data.empty else 0.0
                prev_rejected = float(prev_year_data["sum_false"].sum()) if not prev_year_data.empty else 0.0
                prev_decisions = prev_approved + prev_rejected
                prev_approval_rate = prev_approved / prev_decisions * 100 if prev_decisions > 0 else None
    
                total_delta = None
                if prev_total_value is not None and prev_total_value > 0:
                    total_delta = (year_total_value - prev_total_value) / prev_total_value * 100
                approval_delta = (
                    year_approval_rate - prev_approval_rate
                    if year_approval_rate is not None and prev_approval_rate is not None else None
                )
    
                k1, k2, k3, k4 = st.columns(4)
                k1.metric(
                    "Усього операцій",
                    f"{year_total_value:,.0f}",
                    delta=f"{total_delta:+.1f}%" if total_delta is not None else None,
                    help=f"Порівняння з аналогічним періодом {prev_year} року." if prev_total_value is not None else "Даних за попередній рік немає.",
                )
                k2.metric(
                    "Коефіцієнт погоджень",
                    f"{year_approval_rate:.1f}%" if year_approval_rate is not None else "—",
                    delta=f"{approval_delta:+.1f} в.п." if approval_delta is not None else None,
                    help="Частка погоджених рішень від загальної кількості погоджених і відхилених.",
                )
                k3.metric("Середнє за день", f"{year_daily_avg:,.0f}")
                k4.metric("Днів із даними", f"{year_days_count:,}")
    
                st.divider()
                st.subheader("📈 Динаміка протягом року")
                monthly = year_data.groupby("month", as_index=False).agg(
                    operations=("value", "sum"),
                    approved=("sum_true", "sum"),
                    rejected=("sum_false", "sum"),
                ).sort_values("month")
                monthly["approval_rate"] = np.where(
                    (monthly["approved"] + monthly["rejected"]) > 0,
                    monthly["approved"] / (monthly["approved"] + monthly["rejected"]) * 100,
                    np.nan,
                )
                month_names_ua = {v: k for k, v in MONTHS.items()}
                monthly["month_label"] = monthly["month"].map(
                    lambda value: month_names_ua.get(pd.Period(value).month, value)[:3]
                )
    
                chart_col1, chart_col2 = st.columns(2)
                with chart_col1:
                    st.markdown("**Кількість операцій за місяцями**")
                    fig_year_ops = px.bar(
                        monthly, x="month_label", y="operations",
                        labels={"month_label": "Місяць", "operations": "Кількість"},
                    )
                    fig_year_ops.update_layout(height=340, margin=dict(l=10, r=10, t=15, b=10))
                    st.plotly_chart(fig_year_ops, use_container_width=True)
                with chart_col2:
                    st.markdown("**Коефіцієнт погоджень за місяцями**")
                    approval_monthly = monthly.dropna(subset=["approval_rate"])
                    if not approval_monthly.empty:
                        fig_year_approval = px.line(
                            approval_monthly, x="month_label", y="approval_rate", markers=True,
                            labels={"month_label": "Місяць", "approval_rate": "Погодження, %"},
                        )
                        fig_year_approval.update_layout(height=340, margin=dict(l=10, r=10, t=15, b=10))
                        st.plotly_chart(fig_year_approval, use_container_width=True)
                    else:
                        st.info("Недостатньо даних для розрахунку коефіцієнта погоджень.")
    
                st.divider()
                st.subheader("🏆 Рекорди року")
                peak_row = year_daily.loc[year_daily["value"].idxmax()] if not year_daily.empty else None
                weekday_daily = year_daily.copy()
                if not weekday_daily.empty:
                    weekday_daily["weekday"] = weekday_daily["date"].dt.day_name().map(WEEKDAY_UA)
                    weekday_avg = weekday_daily.groupby("weekday")["value"].mean().reindex(WEEKDAY_ORDER_UA).dropna()
                else:
                    weekday_avg = pd.Series(dtype=float)
    
                best_month = monthly.loc[monthly["approval_rate"].idxmax()] if monthly["approval_rate"].notna().any() else None
                op_year = with_data(df[
                    (df["year"] == summary_year)
                    & (df["operation"] != "Тотал")
                    & (df["date"] <= today)
                ])
                op_totals = op_year.groupby("operation")["value"].sum().sort_values(ascending=False) if not op_year.empty else pd.Series(dtype=float)
    
                r1, r2, r3 = st.columns(3)
                if peak_row is not None:
                    r1.metric("Найактивніший день", f"{peak_row['value']:,.0f}", peak_row["date"].strftime("%d.%m.%Y"))
                if not weekday_avg.empty:
                    r2.metric("Найактивніший день тижня", weekday_avg.idxmax(), f"у середньому {weekday_avg.max():,.0f} операцій")
                if best_month is not None:
                    r3.metric("Найкращий місяць за погодженнями", f"{best_month['approval_rate']:.1f}%", best_month["month_label"])
    
                if not op_totals.empty:
                    st.markdown("**Найчастіші операції за рік**")
                    top_ops = op_totals.head(5).rename_axis("Операція").reset_index(name="Кількість")
                    fig_top_ops = px.bar(
                        top_ops.sort_values("Кількість"), x="Кількість", y="Операція", orientation="h",
                        labels={"Кількість": "Кількість операцій"},
                    )
                    fig_top_ops.update_layout(height=max(260, 42 * len(top_ops)), margin=dict(l=10, r=10, t=15, b=10))
                    st.plotly_chart(fig_top_ops, use_container_width=True)
    
                if prev_year_data.empty:
                    st.info(f"Для порівняння з {prev_year} роком немає достатніх даних.")
                else:
                    st.caption(
                        f"Порівняння з {prev_year} роком за період "
                        f"01.01.{prev_year} – {prev_end.strftime('%d.%m.%Y')}."
                    )
    
    
