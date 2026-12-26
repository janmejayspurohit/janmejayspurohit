"""Redraws assets/heatmap.svg and assets/orbits.svg from public GitHub activity. Needs GITHUB_TOKEN."""
import json
import math
import os
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from urllib.request import Request, urlopen

USER = 'janmejayspurohit'
ASSETS = Path(__file__).parent.parent / 'assets'
CARD, LINE, EMPTY, MUTED, ACCENT = '#050914', '#1d3f66', '#101b30', '#93a9c4', '#58bdff'
LEVELS = ['#1c4a86', '#2b78cf', '#58b4ff', '#e2f4ff']
NIGHT = {21, 22, 23, 0, 1, 2, 3, 4}
CALENDAR = 'contributionCalendar{totalContributions weeks{contributionDays{date weekday contributionCount}}}'
CYCLE = 16  # seconds for the commits to land across the whole heat map


def api(path, body=None):
    request = Request(f'https://api.github.com/{path}', json.dumps(body).encode() if body else None,
                      {'Authorization': f"Bearer {os.environ['GITHUB_TOKEN']}", 'User-Agent': 'profile-readme'})
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def graphql(fields):
    result = api('graphql', {'query': f'{{user(login:"{USER}"){{{fields}}}}}'})
    if 'errors' in result:
        raise RuntimeError(result['errors'])
    return result['data']['user']


def fetch_contributions():
    """The last year's calendar, and the count for every active day since the first year."""
    recent = graphql(f'contributionsCollection{{contributionYears {CALENDAR}}}')['contributionsCollection']
    years = graphql(' '.join(
        f'y{year}:contributionsCollection(from:"{year}-01-01T00:00:00Z",to:"{year}-12-31T23:59:59Z"){{{CALENDAR}}}'
        for year in recent['contributionYears']))
    active = {day['date']: day['contributionCount'] for year in years.values()
              for week in year['contributionCalendar']['weeks'] for day in week['contributionDays'] if day['contributionCount']}
    return recent['contributionCalendar'], active


def fetch_commit_hours():
    """Commits per hour in the author's own time zone. Commits stored in UTC have lost theirs, so they are left out."""
    hours, page, items = Counter(), 1, True
    while items and page <= 10:
        items = api(f'search/commits?q=author:{USER}+is:public&per_page=100&page={page}')['items']
        dates = [item['commit']['author']['date'] for item in items]
        hours.update(int(when[11:13]) for when in dates if not when.endswith('Z'))
        page += 1
    return hours


def text(x, y, content, size, fill=MUTED, extra=''):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" {extra}>{content}</text>'


def heading(x, y, content, size, extra='font-weight="700"'):
    return text(x, y, content, size, '#fff', extra)


def svg(height, label, css, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 {height}" role="img" aria-label="{label}">'
            '<style>text{font-family:-apple-system,BlinkMacSystemFont,"SF Pro Display","Segoe UI",Helvetica,Arial,sans-serif}'
            f'{css}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>'
            f'<rect x="1" y="1" width="878" height="{height - 2}" rx="20" fill="{CARD}" stroke="{LINE}" stroke-width="1.4"/>{body}</svg>\n')


def level(count):
    return sum(count >= limit for limit in (3, 7, 15))


def heatmap(calendar):
    weeks, total, step, size = calendar['weeks'], calendar['totalContributions'], 15.2, 11.6
    busiest = max((day for week in weeks for day in week['contributionDays']), key=lambda day: day['contributionCount'])
    peak = f"{busiest['contributionCount']}, on {date.fromisoformat(busiest['date']):%-d %B}"
    empty, lit, months = [], [], []
    for column, week in enumerate(weeks):
        x = 52 + column * step
        first = date.fromisoformat(week['contributionDays'][0]['date'])
        if first.day <= 7 and column < len(weeks) - 1:
            months.append(text(f'{x:.0f}', 82, f'{first:%b}', 13.5))
        for day in week['contributionDays']:
            y, count = 92 + day['weekday'] * step, day['contributionCount']
            empty.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{size}" height="{size}" rx="2.6" fill="{EMPTY}"/>')
            if count:
                delay = f'style="animation-delay:{column / len(weeks) * (CYCLE - 1) - CYCLE:.2f}s"'
                lit.append(f'<rect class="fall" {delay} x="{x + size / 2 - 1:.1f}" y="{y - 34:.1f}" width="2" height="34" fill="url(#fall)"/>'
                           f'<rect class="day" {delay} x="{x:.1f}" y="{y:.1f}" width="{size}" height="{size}" rx="2.6" fill="{LEVELS[level(count)]}"/>'
                           f'<rect class="ring" {delay} x="{x - 2:.1f}" y="{y - 2:.1f}" width="{size + 4}" height="{size + 4}" rx="5" fill="none" stroke="{LEVELS[3]}" stroke-width="1.6"/>')
    # A day goes dark just before its commits arrive, then lights up again.
    css = (f'.day{{animation:day {CYCLE}s linear infinite}}.fall{{opacity:0;animation:fall {CYCLE}s linear infinite}}'
           f'.ring{{opacity:0;transform-box:fill-box;transform-origin:center;animation:ring {CYCLE}s linear infinite}}'
           '@keyframes day{0%,86%{opacity:1}88%,95%{opacity:0}95.6%,100%{opacity:1}}'
           '@keyframes fall{0%,88%{opacity:0;transform:translateY(-60px)}90%{opacity:1}95%{opacity:1;transform:none}96%,100%{opacity:0;transform:none}}'
           '@keyframes ring{0%{opacity:.9;transform:none}5%,100%{opacity:0;transform:scale(2.1)}}')
    defs = f'<defs><linearGradient id="fall" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{ACCENT}" stop-opacity="0"/><stop offset="1" stop-color="#fff"/></linearGradient></defs>'
    weekdays = [text(18, round(102 + row * step), name, 13) for row, name in ((1, 'Mon'), (3, 'Wed'), (5, 'Fri'))]
    title = f'{total} contributions in the last year'
    return svg(216, f'{title}. Busiest day: {peak}.', css, ''.join([
        defs, heading(20, 40, title, 19, 'font-weight="600"'), text(860, 40, f'Busiest day: {peak}', 15, extra='text-anchor="end"'),
        *months, *weekdays, *empty, *lit]))


def orbits(active):
    """One ring per year, one light per active day."""
    days = {date.fromisoformat(day): count for day, count in active.items()}
    first, x, y = min(days), 143, 154
    span = 102 / max(1, date.today().year - first.year)
    laps = int((date.today() - first) / timedelta(days=365.25))
    rings = [f'<circle cx="{x}" cy="{y}" r="{26 + ring * span:.1f}" fill="none" stroke="{LINE}" stroke-width=".9" opacity=".75"/>'
             for ring in range(date.today().year - first.year + 1)]
    lights = []
    for day, count in days.items():
        angle, radius = math.tau * day.timetuple().tm_yday / 365.25 - math.pi / 2, 26 + (day.year - first.year) * span
        lights.append(f'<circle cx="{x + radius * math.cos(angle):.1f}" cy="{y + radius * math.sin(angle):.1f}" '
                      f'r="{1.5 + 0.5 * math.sqrt(count):.1f}" fill="{LEVELS[min(3, level(count) + 1)]}" opacity=".92"/>')
    sun = (f'<defs><radialGradient id="sun"><stop offset="0" stop-color="#fff"/><stop offset=".35" stop-color="{LEVELS[3]}"/>'
           f'<stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></radialGradient></defs><circle cx="{x}" cy="{y}" r="17" fill="url(#sun)"/>')
    return laps, ''.join([*rings, f'<g class="orbit" style="transform-origin:{x}px {y}px">', *lights, '</g>', sun,
                          heading(285, 104, laps, 64), heading(285, 134, 'laps of the Sun', 19, 'font-weight="600"'),
                          text(285, 164, 'Each ring is a year,', 14.5), text(285, 184, 'each light a day', 14.5), text(285, 204, 'I contributed.', 14.5)])


def night_shift(hours):
    """A 24-hour dial with midnight at the top and the night hours in white."""
    x, y, total, most = 576, 154, sum(hours.values()), max(hours.values())
    share = round(100 * sum(hours[hour] for hour in NIGHT) / total)
    bars = []
    for hour in range(24):
        angle, end = math.tau * (hour + 0.5) / 24 - math.pi / 2, 56.5 + 56 * hours[hour] / most
        color = (LEVELS[3] if hour in NIGHT else LEVELS[1]) if hours[hour] else LINE
        bars.append(f'<line x1="{x + 56 * math.cos(angle):.1f}" y1="{y + 56 * math.sin(angle):.1f}" x2="{x + end * math.cos(angle):.1f}" '
                    f'y2="{y + end * math.sin(angle):.1f}" stroke="{color}" stroke-width="8" stroke-linecap="round"/>')
    moon = f'<path d="M{x + 8} {y - 24}a25 25 0 1 0 16 34a20 20 0 0 1 -16 -34z" fill="{LEVELS[3]}"/>'
    return share, ''.join([f'<circle cx="{x}" cy="{y}" r="50" fill="none" stroke="{LINE}"/>', *bars, moon,
                           heading(712, 104, f'{share}%', 56), heading(712, 134, 'night shift', 19, 'font-weight="600"'),
                           text(712, 164, 'Commits between', 14.5), text(712, 184, '9 pm and 5 am.', 14.5), text(712, 204, f'{total} public commits.', 14.5)])


def main():
    calendar, active = fetch_contributions()
    laps, left = orbits(active)
    share, right = night_shift(fetch_commit_hours())
    (ASSETS / 'heatmap.svg').write_text(heatmap(calendar))
    (ASSETS / 'orbits.svg').write_text(svg(
        312, f'{laps} laps of the Sun since my first contribution. {share}% of public commits are between 9 pm and 5 am.',
        '.orbit{animation:orbit 120s linear infinite}@keyframes orbit{to{transform:rotate(360deg)}}',
        f'{left}<path d="M438 34V278" stroke="{LINE}"/>{right}'))


if __name__ == '__main__':
    main()
