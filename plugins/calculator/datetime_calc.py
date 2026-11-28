"""Date, time, timezone, and calendar calculation engine for KITE (Raycast-style)."""
from datetime import datetime, date, timedelta, timezone, tzinfo
import re
from typing import Callable, Optional, Tuple
import zoneinfo

# City & Airport Code to IANA timezone
CITY_TIMEZONES = {
    'tokyo': 'Asia/Tokyo', 'tyo': 'Asia/Tokyo', 'hnd': 'Asia/Tokyo', 'nrt': 'Asia/Tokyo',
    'london': 'Europe/London', 'ldn': 'Europe/London', 'lhr': 'Europe/London',
    'paris': 'Europe/Paris', 'cdg': 'Europe/Paris',
    'berlin': 'Europe/Berlin', 'frankfurt': 'Europe/Berlin', 'munich': 'Europe/Berlin',
    'rome': 'Europe/Rome', 'milan': 'Europe/Rome',
    'madrid': 'Europe/Madrid', 'barcelona': 'Europe/Madrid',
    'amsterdam': 'Europe/Amsterdam', 'ams': 'Europe/Amsterdam',
    'dublin': 'Europe/Dublin', 'zurich': 'Europe/Zurich', 'geneva': 'Europe/Zurich',
    'lisbon': 'Europe/Lisbon', 'stockholm': 'Europe/Stockholm', 'oslo': 'Europe/Oslo',
    'copenhagen': 'Europe/Copenhagen', 'warsaw': 'Europe/Warsaw', 'prague': 'Europe/Prague',
    'vienna': 'Europe/Vienna', 'athens': 'Europe/Athens', 'istanbul': 'Europe/Istanbul',
    'sf': 'America/Los_Angeles', 'san francisco': 'America/Los_Angeles', 'sfo': 'America/Los_Angeles',
    'la': 'America/Los_Angeles', 'los angeles': 'America/Los_Angeles', 'lax': 'America/Los_Angeles',
    'seattle': 'America/Los_Angeles', 'portland': 'America/Los_Angeles', 'vancouver': 'America/Vancouver',
    'nyc': 'America/New_York', 'new york': 'America/New_York', 'jfk': 'America/New_York',
    'boston': 'America/New_York', 'miami': 'America/New_York', 'atlanta': 'America/New_York',
    'toronto': 'America/Toronto', 'montreal': 'America/Toronto',
    'chicago': 'America/Chicago', 'ord': 'America/Chicago', 'austin': 'America/Chicago',
    'dallas': 'America/Chicago', 'mexico city': 'America/Mexico_City',
    'denver': 'America/Denver', 'phoenix': 'America/Phoenix',
    'honolulu': 'Pacific/Honolulu', 'anchorage': 'America/Anchorage',
    'são paulo': 'America/Sao_Paulo', 'sao paulo': 'America/Sao_Paulo',
    'buenos aires': 'America/Argentina/Buenos_Aires', 'santiago': 'America/Santiago',
    'bogota': 'America/Bogota', 'lima': 'America/Lima',
    'sydney': 'Australia/Sydney', 'melbourne': 'Australia/Melbourne', 'brisbane': 'Australia/Brisbane',
    'perth': 'Australia/Perth', 'auckland': 'Pacific/Auckland',
    'singapore': 'Asia/Singapore', 'sin': 'Asia/Singapore',
    'hong kong': 'Asia/Hong_Kong', 'hkg': 'Asia/Hong_Kong',
    'seoul': 'Asia/Seoul', 'icn': 'Asia/Seoul',
    'taipei': 'Asia/Taipei', 'shanghai': 'Asia/Shanghai', 'beijing': 'Asia/Shanghai',
    'bangkok': 'Asia/Bangkok', 'jakarta': 'Asia/Jakarta', 'manila': 'Asia/Manila',
    'dubai': 'Asia/Dubai', 'dxb': 'Asia/Dubai', 'riyadh': 'Asia/Riyadh',
    'tel aviv': 'Asia/Jerusalem', 'jerusalem': 'Asia/Jerusalem',
    'delhi': 'Asia/Kolkata', 'mumbai': 'Asia/Kolkata', 'bangalore': 'Asia/Kolkata',
    'bengaluru': 'Asia/Kolkata', 'chennai': 'Asia/Kolkata', 'hyderabad': 'Asia/Kolkata',
    'kolkata': 'Asia/Kolkata', 'pune': 'Asia/Kolkata',
    'cairo': 'Africa/Cairo', 'johannesburg': 'Africa/Johannesburg',
    'lagos': 'Africa/Lagos', 'nairobi': 'Africa/Nairobi',
    # Standard timezone abbreviations
    'utc': 'UTC', 'gmt': 'UTC', 'z': 'UTC',
    'pt': 'America/Los_Angeles', 'mt': 'America/Denver',
    'ct': 'America/Chicago', 'et': 'America/New_York',
    'ist': 'Asia/Kolkata', 'jst': 'Asia/Tokyo', 'kst': 'Asia/Seoul',
    'sgt': 'Asia/Singapore', 'hkt': 'Asia/Hong_Kong',
    'bst': 'Europe/London', 'cet': 'Europe/Paris', 'cest': 'Europe/Paris',
    'eet': 'Europe/Athens', 'aest': 'Australia/Sydney', 'awst': 'Australia/Perth',
    'nzst': 'Pacific/Auckland',
}

FIXED_TZ_OFFSETS = {
    'pst': -8, 'pdt': -7, 'mst': -7, 'mdt': -6,
    'cst': -6, 'cdt': -5, 'est': -5, 'edt': -4,
    'aedt': 11, 'acst': 9.5, 'gst': 4, 'msk': 3,
}

MONTH_NAMES = {
    'jan': 1, 'january': 1, 'feb': 2, 'february': 2, 'mar': 3, 'march': 3,
    'apr': 4, 'april': 4, 'may': 5, 'jun': 6, 'june': 6, 'jul': 7, 'july': 7,
    'aug': 8, 'august': 8, 'sep': 9, 'sept': 9, 'september': 9, 'oct': 10, 'october': 10,
    'nov': 11, 'november': 11, 'dec': 12, 'december': 12,
}

WEEKDAY_NAMES = {
    'monday': 0, 'mon': 0, 'tuesday': 1, 'tue': 1, 'wednesday': 2, 'wed': 2,
    'thursday': 3, 'thu': 3, 'friday': 4, 'fri': 4, 'saturday': 5, 'sat': 5,
    'sunday': 6, 'sun': 6,
}


def get_tz(city_or_abbr: str) -> Optional[tzinfo]:
    key = city_or_abbr.strip().lower()
    if key in FIXED_TZ_OFFSETS:
        hrs = FIXED_TZ_OFFSETS[key]
        return timezone(timedelta(hours=hrs), name=city_or_abbr.strip().upper())
    iana = CITY_TIMEZONES.get(key)
    if not iana:
        try:
            return zoneinfo.ZoneInfo(city_or_abbr.strip())
        except Exception:
            return None
    try:
        return zoneinfo.ZoneInfo(iana)
    except Exception:
        return None


def format_clock_time(dt: datetime) -> str:
    return dt.strftime('%I:%M %p').lstrip('0')


def format_full_date(dt: datetime | date) -> str:
    return dt.strftime('%a, %b %-d, %Y')


def _parse_date_token(tok: str, today: date) -> Optional[date]:
    s = tok.strip().lower()
    if s == 'today' or s == 'now':
        return today
    if s == 'tomorrow':
        return today + timedelta(days=1)
    if s == 'yesterday':
        return today - timedelta(days=1)
    if s in WEEKDAY_NAMES:
        target_wd = WEEKDAY_NAMES[s]
        ahead = (target_wd - today.weekday()) % 7
        return today + timedelta(days=ahead if ahead > 0 else 7)
    # "31 Mar" or "31 Mar 2026"
    m_dmy = re.match(r'^(\d{1,2})\s+([a-zA-Z]+)(?:,?\s+(\d{4}))?$', s)
    if m_dmy and m_dmy.group(2) in MONTH_NAMES:
        d_val, m_val = int(m_dmy.group(1)), MONTH_NAMES[m_dmy.group(2)]
        yr = int(m_dmy.group(3)) if m_dmy.group(3) else today.year
        dt = date(yr, m_val, d_val)
        if not m_dmy.group(3) and dt < today:
            dt = date(yr + 1, m_val, d_val)
        return dt
    # "August 5" or "August 5, 2026"
    m_mdy = re.match(r'^([a-zA-Z]+)\s+(\d{1,2})(?:,?\s+(\d{4}))?$', s)
    if m_mdy and m_mdy.group(1) in MONTH_NAMES:
        m_val, d_val = MONTH_NAMES[m_mdy.group(1)], int(m_mdy.group(2))
        yr = int(m_mdy.group(3)) if m_mdy.group(3) else today.year
        dt = date(yr, m_val, d_val)
        if not m_mdy.group(3) and dt < today:
            dt = date(yr + 1, m_val, d_val)
        return dt
    # Month name alone -> 1st of month
    if s in MONTH_NAMES:
        m_val = MONTH_NAMES[s]
        dt = date(today.year, m_val, 1)
        if dt < today:
            dt = date(today.year + 1, m_val, 1)
        return dt
    # ISO date YYYY-MM-DD
    m_iso = re.match(r'^(\d{4})-(\d{2})-(\d{2})$', s)
    if m_iso:
        return date(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3)))
    return None


def _add_months(d: date, months: int) -> date:
    total = (d.year * 12 + (d.month - 1)) + months
    yr, m0 = divmod(total, 12)
    month = m0 + 1
    # Clamp day to last valid day of target month
    if month == 12:
        last_d = 31
    else:
        last_d = (date(yr, month + 1, 1) - timedelta(days=1)).day
    return date(yr, month, min(d.day, last_d))


class DateTimeEngine:
    """Strategy class responsible for dates, times, timezones, and duration conversions."""

    def can_handle(self, clean_query: str) -> bool:
        q = clean_query.strip().lower()
        if q in ('now', 'today', 'tomorrow', 'yesterday', 'time'):
            return True
        if q.startswith(('time in ', 'time diff ', 'diff ', 'now in ', 'days until ', 'days since ', 'days between ', 'workdays left', 'workhours in ', 'days left')):
            return True
        if re.match(r'^\d+(?::\d+)?\s*(?:am|pm)?\s+[a-zA-Z\s]+?\s+(?:in|to)\s+[a-zA-Z\s]+$', clean_query, re.I):
            return True
        if re.match(r'^time\s+\d+(?:\.\d+)?\s*(?:hours?|hrs?|h|mins?|minutes?|m)\s+ago$', q):
            return True
        if re.match(r'^(?:in\s+)?\d+\s+(?:days?|weeks?|wks?|months?|years?)(?:\s+(?:ago|from\s+(?:now|today)))?$', q):
            if q.endswith(('ago', 'from now', 'from today')) or q.startswith('in '):
                return True
        if re.search(r'\b(?:week\s+\d+|to\s+timespan|to\s+mixed|from\s+\d{9,10}\s+to\s+\d{9,10})\b', q):
            return True
        if re.match(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$', clean_query.strip()):
            return True
        if re.match(r'^(?:today|tomorrow|yesterday|monday|tuesday|wednesday|thursday|friday|saturday|sunday|[a-zA-Z]+\s+\d+(?:,\s*\d{4})?)\s*[+-]\s*\d+(?:\s+(?:days?|weeks?|months?|years?))?$', q):
            return True
        if re.match(r'^\d+:\d+(?:\s*(?:am|pm))?\s*[+-]\s*\d+(?:\.\d+)?(?:\s*(?:hours?|hrs?|h|mins?|minutes?))?$', q):
            return True
        if re.match(r'^[a-zA-Z]+\s+in\s+\d+\s+weeks?$', q):
            return True
        if re.match(r'^\d+(?:\.\d+)?\s*h\s+in\s+workdays$', q):
            return True
        if re.match(r'^\d+\s+months\s+in\s+years(?:\s+and\s+months)?$', q):
            return True
        return False

    def handle(
        self,
        clean_query: str,
        eval_numeric_fn: Callable[[str], Optional[float]],
    ) -> Optional[Tuple[str, str]]:
        now = datetime.now()
        today = now.date()
        q = clean_query.strip()
        q_low = q.lower()

        # 1. Immediate keywords
        if q_low in ('now', 'time'):
            return format_clock_time(now), format_full_date(now)
        if q_low == 'today':
            return format_full_date(now), format_clock_time(now)
        if q_low == 'tomorrow':
            return format_full_date(now + timedelta(days=1)), 'Tomorrow'
        if q_low == 'yesterday':
            return format_full_date(now - timedelta(days=1)), 'Yesterday'

        # 2. ISO 8601 Zulu format: "2024-03-15T14:30:00Z"
        if re.match(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$', q):
            try:
                utc_dt = datetime.fromisoformat(q.replace('Z', '+00:00'))
                local_dt = utc_dt.astimezone()
                return f"{format_full_date(local_dt)} at {format_clock_time(local_dt)}", f"Local time from UTC ({q})"
            except Exception:
                pass

        # 3a. "time in 4 hours in San Francisco"
        m_rel_tz = re.match(
            r'^time\s+in\s+(\d+(?:\.\d+)?)\s*(hours?|hrs?|h|mins?|minutes?|days?|d)\s+in\s+([a-zA-Z\s]+)$',
            q, re.I,
        )
        if m_rel_tz:
            qty = float(m_rel_tz.group(1))
            u = m_rel_tz.group(2).lower()
            city = m_rel_tz.group(3).strip()
            tz = get_tz(city)
            if tz:
                delta = timedelta(days=qty) if u.startswith('d') else timedelta(minutes=qty) if u.startswith('m') else timedelta(hours=qty)
                target_dt = datetime.now(tz) + delta
                return format_clock_time(target_dt), f"{format_full_date(target_dt)} · {city.title()} (+{qty:g} {u})"

        # 3b. "time in 4 hours" / "time 2 hours ago"
        m_rel_time = re.match(r'^time\s+in\s+(\d+(?:\.\d+)?)\s*(hours?|hrs?|h|mins?|minutes?|m|days?|d)$', q, re.I)
        if m_rel_time:
            qty = float(m_rel_time.group(1))
            u = m_rel_time.group(2).lower()
            delta = timedelta(days=qty) if u.startswith('d') else timedelta(minutes=qty) if u.startswith('m') else timedelta(hours=qty)
            res = now + delta
            return format_clock_time(res), f"{format_full_date(res)} (+{qty:g} {u})"

        m_ago_time = re.match(r'^time\s+(\d+(?:\.\d+)?)\s*(hours?|hrs?|h|mins?|minutes?|m)\s+ago$', q, re.I)
        if m_ago_time:
            qty = float(m_ago_time.group(1))
            u = m_ago_time.group(2).lower()
            delta = timedelta(minutes=qty) if u.startswith('m') else timedelta(hours=qty)
            res = now - delta
            return format_clock_time(res), f"{format_full_date(res)} (-{qty:g} {u})"

        # 3c. "time in tokyo + 4 hours" or "time in tokyo - 2 hours"
        m_time_in_math = re.match(r'^time\s+in\s+([a-zA-Z\s]+?)\s*([+-])\s*(\d+(?:\.\d+)?)\s*(hours?|hrs?|h|mins?|minutes?|m)$', q, re.I)
        if m_time_in_math:
            city = m_time_in_math.group(1).strip()
            sign = 1.0 if m_time_in_math.group(2) == '+' else -1.0
            qty = float(m_time_in_math.group(3)) * sign
            u = m_time_in_math.group(4).lower()
            tz = get_tz(city)
            if tz:
                delta = timedelta(minutes=qty) if u.startswith('m') else timedelta(hours=qty)
                city_dt = datetime.now(tz) + delta
                return format_clock_time(city_dt), f"{format_full_date(city_dt)} · {city.title()} ({qty:+g}{'m' if u.startswith('m') else 'h'})"

        # 3d. "time in tokyo" / "now in UTC"
        m_time_in = re.match(r'^(?:time|now)\s+in\s+([a-zA-Z\s]+)$', q, re.I)
        if m_time_in:
            city = m_time_in.group(1).strip()
            tz = get_tz(city)
            if tz:
                city_now = datetime.now(tz)
                label = city.upper() if len(city) <= 4 else city.title()
                tz_abbr = city_now.tzname() or ''
                sub = f"{format_full_date(city_now)} · {label}" + (f" ({tz_abbr})" if tz_abbr else "")
                return format_clock_time(city_now), sub

        # 4. Time Diff: "time diff Paris", "diff Paris"
        m_diff = re.match(r'^(?:time\s+)?diff\s+([a-zA-Z\s]+)$', q, re.I)
        if m_diff:
            city = m_diff.group(1).strip()
            tz = get_tz(city)
            if tz:
                local_now = datetime.now().astimezone()
                target_now = datetime.now(tz)
                t_off = target_now.utcoffset()
                l_off = local_now.utcoffset()
                if t_off is not None and l_off is not None:
                    diff_h = (t_off.total_seconds() - l_off.total_seconds()) / 3600.0
                    sign = '+' if diff_h >= 0 else ''
                    h_str = f"{sign}{diff_h:g} {'hour' if abs(diff_h) == 1 else 'hours'}"
                    return h_str, f"{city.title()} is {h_str} compared to you ({format_clock_time(target_now)})"

        # 5. Timezone Conversion: "5pm ldn in sf", "4:00 PT in UTC", "14:30 CET to PST"
        m_conv_tz = re.match(r'^(\d+)(?::(\d+))?\s*(am|pm)?\s+([a-zA-Z\s]+?)\s+(?:in|to)\s+([a-zA-Z\s]+)$', q, re.I)
        if m_conv_tz:
            h = int(m_conv_tz.group(1))
            m = int(m_conv_tz.group(2) or 0)
            ampm = (m_conv_tz.group(3) or '').lower()
            if ampm == 'pm' and h < 12:
                h += 12
            elif ampm == 'am' and h == 12:
                h = 0
            src_city = m_conv_tz.group(4).strip()
            tgt_city = m_conv_tz.group(5).strip()
            src_tz = get_tz(src_city)
            tgt_tz = get_tz(tgt_city)
            if src_tz and tgt_tz and 0 <= h <= 23 and 0 <= m <= 59:
                src_dt = datetime.now(src_tz).replace(hour=h, minute=m, second=0, microsecond=0)
                tgt_dt = src_dt.astimezone(tgt_tz)
                label = tgt_city.upper() if len(tgt_city) <= 4 else tgt_city.title()
                return format_clock_time(tgt_dt), f"{label} ({format_full_date(tgt_dt)})"

        # 6. Relative date offsets: "35 days ago", "2 weeks ago", "5 days from now", "in 10 days"
        m_offset = re.match(r'^(?:in\s+)?(\d+)\s+(days?|weeks?|wks?|months?|years?|yrs?)(?:\s+(ago|from\s+now|from\s+today))?$', q_low)
        if m_offset and (q_low.startswith('in ') or m_offset.group(3)):
            qty = int(m_offset.group(1))
            unit = m_offset.group(2)
            sign = -1 if (m_offset.group(3) == 'ago') else 1
            if unit.startswith('w'):
                target_d = today + timedelta(weeks=qty * sign)
            elif unit.startswith('m'):
                target_d = _add_months(today, qty * sign)
            elif unit.startswith('y'):
                target_d = _add_months(today, qty * 12 * sign)
            else:
                target_d = today + timedelta(days=qty * sign)
            return format_full_date(target_d), q

        # 7. Weekday in N weeks: "monday in 3 weeks"
        m_rel_day = re.match(r'^([a-zA-Z]+)\s+in\s+(\d+)\s+weeks?$', q_low)
        if m_rel_day and m_rel_day.group(1) in WEEKDAY_NAMES:
            day_name = m_rel_day.group(1)
            weeks = int(m_rel_day.group(2))
            target_wd = WEEKDAY_NAMES[day_name]
            days_ahead = (target_wd - now.weekday()) % 7
            if days_ahead == 0:
                days_ahead = 7
            target_date = today + timedelta(days=days_ahead + (weeks - 1) * 7)
            return format_full_date(target_date), f"{day_name.title()} in {weeks} weeks"

        # 8. "days until X" / "days since X" / "days between X and Y"
        m_between = re.match(r'^days\s+between\s+(.+?)\s+and\s+(.+)$', q, re.I)
        if m_between:
            d1 = _parse_date_token(m_between.group(1), today)
            d2 = _parse_date_token(m_between.group(2), today)
            if d1 and d2:
                diff = abs((d2 - d1).days)
                return f"{diff} {'day' if diff == 1 else 'days'}", f"{format_full_date(d1)} → {format_full_date(d2)}"

        m_until = re.match(r'^days\s+(until|since)\s+(.*)$', q, re.I)
        if m_until:
            kind_u = m_until.group(1).lower()
            target_str = m_until.group(2).strip()
            dt = _parse_date_token(target_str, today)
            if dt:
                if kind_u == 'since':
                    if dt > today:
                        dt = date(dt.year - 1, dt.month, dt.day)
                    diff_days = (today - dt).days
                else:
                    diff_days = (dt - today).days
                return f"{diff_days} {'day' if diff_days == 1 else 'days'}", f"{'Since' if kind_u == 'since' else 'Until'} {format_full_date(dt)}"

        # 9. Days/workdays left in month
        if q_low in ('days left in this month', 'days left in month'):
            next_m = now.month + 1 if now.month < 12 else 1
            next_y = now.year if now.month < 12 else now.year + 1
            last_day = (date(next_y, next_m, 1) - timedelta(days=1)).day
            left = last_day - now.day
            return f"{left} {'day' if left == 1 else 'days'}", f"Remaining in {now.strftime('%B')}"

        if q_low in ('workdays left in this month', 'workdays left'):
            next_m = now.month + 1 if now.month < 12 else 1
            next_y = now.year if now.month < 12 else now.year + 1
            last_day_dt = date(next_y, next_m, 1) - timedelta(days=1)
            cur = today + timedelta(days=1)
            workdays = 0
            while cur <= last_day_dt:
                if cur.weekday() < 5:
                    workdays += 1
                cur += timedelta(days=1)
            return f"{workdays} {'workday' if workdays == 1 else 'workdays'}", f"Weekdays left in {now.strftime('%B')}"

        # 10. Workhours in year / hours in workdays
        m_wh = re.match(r'^workhours\s+in\s+(\d{4})$', q, re.I)
        if m_wh:
            yr = int(m_wh.group(1))
            d, end = date(yr, 1, 1), date(yr, 12, 31)
            weekdays = 0
            while d <= end:
                if d.weekday() < 5:
                    weekdays += 1
                d += timedelta(days=1)
            return f"{weekdays * 8:,} hours", f"{weekdays} workdays in {yr}"

        m_h_wd = re.match(r'^(\d+(?:\.\d+)?)\s*(?:h|hours?)\s+in\s+workdays$', q, re.I)
        if m_h_wd:
            hours = float(m_h_wd.group(1))
            return f"{hours / 8.0:g} workdays", f"{hours:g} hours at 8h/day"

        # 11. Week number: "week 44 2026"
        m_week = re.match(r'^week\s+(\d+)\s+(\d{4})$', q, re.I)
        if m_week:
            w, yr = int(m_week.group(1)), int(m_week.group(2))
            try:
                first_d = date.fromisocalendar(yr, w, 1)
                last_d = date.fromisocalendar(yr, w, 7)
                return f"{first_d.strftime('%b %-d')} – {last_d.strftime('%b %-d, %Y')}", f"Week {w} of {yr}"
            except Exception:
                pass

        # 12. Date arithmetic: "August 5 + 5", "today + 5 days", "monday + 2 weeks"
        m_date_math = re.match(r'^(.+?)\s*([+-])\s*(\d+)(?:\s+(days?|weeks?|months?|years?))?$', q, re.I)
        if m_date_math:
            base_dt = _parse_date_token(m_date_math.group(1), today)
            if base_dt:
                sign = 1 if m_date_math.group(2) == '+' else -1
                qty = int(m_date_math.group(3)) * sign
                u = (m_date_math.group(4) or 'days').lower()
                if u.startswith('w'):
                    res_dt = base_dt + timedelta(weeks=qty)
                    lbl = f"{qty:+d} weeks"
                elif u.startswith('m'):
                    res_dt = _add_months(base_dt, qty)
                    lbl = f"{qty:+d} months"
                elif u.startswith('y'):
                    res_dt = _add_months(base_dt, qty * 12)
                    lbl = f"{qty:+d} years"
                else:
                    res_dt = base_dt + timedelta(days=qty)
                    lbl = f"{qty:+d} days"
                return format_full_date(res_dt), lbl

        # 13. Clock math: "3:45pm + 5", "3:45pm - 2 hours"
        m_add_hr = re.match(r'^(\d+):(\d+)\s*(am|pm)?\s*([+-])\s*(\d+(?:\.\d+)?)(?:\s*(hours?|hrs?|h|mins?|minutes?|m))?$', q, re.I)
        if m_add_hr:
            h, m_val = int(m_add_hr.group(1)), int(m_add_hr.group(2))
            ampm = (m_add_hr.group(3) or '').lower()
            if ampm == 'pm' and h < 12:
                h += 12
            elif ampm == 'am' and h == 12:
                h = 0
            sign = 1.0 if m_add_hr.group(4) == '+' else -1.0
            qty = float(m_add_hr.group(5)) * sign
            u = (m_add_hr.group(6) or 'hours').lower()
            delta = timedelta(minutes=qty) if u.startswith('m') else timedelta(hours=qty)
            base_t = now.replace(hour=h, minute=m_val, second=0, microsecond=0)
            res_t = base_t + delta
            return format_clock_time(res_t), f"{m_add_hr.group(1)}:{m_val:02d}{ampm} {qty:+g}{'m' if u.startswith('m') else 'h'}"

        # 14. Durations: "145 mins to timespan", "90 seconds to mixed"
        m_span = re.match(r'^(\d+(?:\.\d+)?)\s*(mins?|minutes?|secs?|seconds?|hours?|hrs?)\s+to\s+(?:timespan|mixed)$', q, re.I)
        if m_span:
            val = float(m_span.group(1))
            unit = m_span.group(2).lower()
            sec = val * 60.0 if unit.startswith('min') else val if unit.startswith('sec') else val * 3600.0
            h = int(sec // 3600)
            m_val = int((sec % 3600) // 60)
            s = int(sec % 60)
            parts = []
            if h > 0:
                parts.append(f"{h} {'hour' if h == 1 else 'hours'}")
            if m_val > 0:
                parts.append(f"{m_val} {'minute' if m_val == 1 else 'minutes'}")
            if s > 0 or not parts:
                parts.append(f"{s} {'second' if s == 1 else 'seconds'}")
            return " ".join(parts), f"{val:g} {unit}"

        # 15. "100 months in years and months"
        m_m_ym = re.match(r'^(\d+)\s+months\s+in\s+years(?:\s+and\s+months)?$', q, re.I)
        if m_m_ym:
            tot_m = int(m_m_ym.group(1))
            y, rem_m = divmod(tot_m, 12)
            return f"{y} {'year' if y == 1 else 'years'} {rem_m} {'month' if rem_m == 1 else 'months'}", f"{tot_m} months"

        # 16. Unix timestamp diff
        m_unix = re.match(r'^from\s+(\d{9,10})\s+to\s+(\d{9,10})$', q, re.I)
        if m_unix:
            diff = abs(int(m_unix.group(2)) - int(m_unix.group(1)))
            h, rem = divmod(diff, 3600)
            mins, sec = divmod(rem, 60)
            parts = [p for p in (f"{h}h" if h else '', f"{mins}m" if mins else '', f"{sec}s" if sec or (not h and not mins) else '') if p]
            return " ".join(parts), f"{diff:,} seconds"

        return None
