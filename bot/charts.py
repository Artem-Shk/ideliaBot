import io
from collections import defaultdict
from datetime import date, timedelta

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from bot.database import Subscription
from bot.recurrence import advance_charge_date

MONTHS_AHEAD = 6

plt.rcParams["font.family"] = "DejaVu Sans"


def _project_events(subs: list[Subscription], until: date) -> list[tuple[date, float, str, int]]:
    events: list[tuple[date, float, str, int]] = []
    for sub in subs:
        d = sub.next_charge_date
        while d <= until:
            events.append((d, sub.amount, sub.service_name, sub.id))
            if sub.recurrence == "once":
                break
            d = advance_charge_date(d, sub.recurrence)
    events.sort(key=lambda x: x[0])
    return events


def _monthly_totals(events: list[tuple[date, float, str, int]]) -> dict[date, float]:
    totals: dict[date, float] = defaultdict(float)
    for when, amount, _, _ in events:
        key = date(when.year, when.month, 1)
        totals[key] += amount
    return dict(sorted(totals.items()))


def build_charges_chart(subs: list[Subscription]) -> bytes:
    today = date.today()
    until = today + timedelta(days=MONTHS_AHEAD * 31)
    events = _project_events(subs, until)
    monthly = _monthly_totals(events)

    fig, (ax_timeline, ax_monthly) = plt.subplots(
        2,
        1,
        figsize=(10, 7),
        gridspec_kw={"height_ratios": [2, 1]},
        dpi=120,
    )
    fig.patch.set_facecolor("#fafafa")

    colors = plt.cm.tab10.colors
    sub_colors = {sub.id: colors[i % len(colors)] for i, sub in enumerate(subs)}

    for when, amount, name, sub_id in events:
        color = sub_colors[sub_id]
        ax_timeline.bar(
            when,
            amount,
            width=0.8,
            color=color,
            alpha=0.85,
            edgecolor="white",
            linewidth=0.5,
        )
        label = name if len(name) <= 18 else name[:16] + "…"
        ax_timeline.text(
            when,
            amount,
            f" {label}",
            fontsize=7,
            va="bottom",
            rotation=45,
            ha="left",
        )

    ax_timeline.axvline(today, color="#e74c3c", linestyle="--", linewidth=1.2, label="Сегодня")
    ax_timeline.set_ylabel("Сумма, ₽")
    ax_timeline.set_title(f"Списания на {MONTHS_AHEAD} мес. вперёд", fontsize=12, fontweight="bold")
    ax_timeline.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m"))
    ax_timeline.xaxis.set_major_locator(mdates.WeekdayLocator(interval=2))
    ax_timeline.grid(axis="y", alpha=0.3)
    ax_timeline.legend(loc="upper right", fontsize=8)

    if monthly:
        months = list(monthly.keys())
        amounts = list(monthly.values())
        bars = ax_monthly.bar(
            months,
            amounts,
            width=20,
            color="#3498db",
            alpha=0.9,
            edgecolor="white",
        )
        for bar, val in zip(bars, amounts):
            ax_monthly.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height(),
                f"{int(val) if val == int(val) else val:.0f}₽",
                ha="center",
                va="bottom",
                fontsize=9,
            )
        ax_monthly.set_ylabel("Итого, ₽")
        ax_monthly.set_title("Сумма списаний по месяцам", fontsize=11)
        ax_monthly.xaxis.set_major_formatter(mdates.DateFormatter("%m.%Y"))
        ax_monthly.grid(axis="y", alpha=0.3)

    total = sum(a for _, a, _, _ in events)
    active_count = len(subs)
    fig.text(
        0.5,
        0.01,
        f"Подписок: {active_count}  |  Списаний в периоде: {len(events)}  |  Всего: {int(total) if total == int(total) else round(total, 2)}₽",
        ha="center",
        fontsize=9,
        color="#555",
    )

    plt.tight_layout(rect=[0, 0.03, 1, 1])
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    buf.seek(0)
    return buf.getvalue()


def chart_caption(subs: list[Subscription]) -> str:
    total_monthly = sum(s.amount for s in subs)
    n = len(subs)
    if n == 1:
        return f"📊 График: {n} подписка, ~{int(total_monthly)}₽/мес."
    return f"📊 График: {n} подписок, ~{int(total_monthly)}₽/мес. (если все в одном месяце)"
