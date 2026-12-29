import base64
import datetime
import json
import os
import sys
import urllib.error
import urllib.request

GITHUB_TOKEN = os.environ["GITHUB_TOKEN"]
USERNAME = os.environ["USERNAME"]
OUTPUT_FILE = "xp-contributions.svg"
LOGO_FILE = "xp-logo.png"

GRAPHQL_QUERY = """
query($userName: String!) {
  user(login: $userName) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            contributionCount
            date
          }
        }
      }
    }
  }
}
"""


def fetch_contributions(username: str, token: str, fallback_token: str = "") -> dict:
    payload = json.dumps(
        {"query": GRAPHQL_QUERY, "variables": {"userName": username}}
    ).encode("utf-8")

    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "xp-contribution-graph",
        },
    )

    try:
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 401 and fallback_token and fallback_token != token:
            print("Metrics token rejected; retrying with the Actions token.", file=sys.stderr)
            return fetch_contributions(username, fallback_token)
        raise RuntimeError(f"GitHub API HTTP {e.code}: {e.read().decode()}") from e

    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL errors: {data['errors']}")

    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def get_xp_color(count: int) -> str:
    if count == 0:
        return "#FFFFFF"
    if count <= 2:
        return "#9BE9A8"
    if count <= 5:
        return "#40C463"
    if count <= 9:
        return "#30A14E"
    return "#216E39"


def load_logo_base64(path: str) -> str:
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode("ascii")


def build_svg(calendar: dict, username: str) -> str:
    weeks = calendar["weeks"]
    total = calendar["totalContributions"]

    cell_size = 11
    cell_gap = 2
    step = cell_size + cell_gap
    num_weeks = len(weeks)

    grid_width = num_weeks * step - cell_gap
    grid_height = 7 * step - cell_gap

    # Layout dimensions
    outer_pad = 12
    titlebar_height = 28
    border_width = 3
    inner_pad = 16
    month_label_height = 18
    footer_height = 22

    content_width = grid_width + inner_pad * 2 + 28  # extra space for day labels
    content_height = (
        inner_pad
        + month_label_height
        + grid_height
        + footer_height
        + inner_pad
    )

    window_width = content_width + border_width * 2
    window_height = titlebar_height + content_height + border_width

    svg_width = window_width + outer_pad * 2
    svg_height = window_height + outer_pad * 2

    grid_x0 = outer_pad + border_width + inner_pad + 26
    grid_y0 = outer_pad + titlebar_height + inner_pad + month_label_height

    # Generate month labels
    month_labels = []
    last_month = None
    for w_idx, week in enumerate(weeks):
        if not week["contributionDays"]:
            continue
        first_day = week["contributionDays"][0]["date"]
        dt = datetime.date.fromisoformat(first_day)
        if dt.month != last_month and (w_idx == 0 or dt.day <= 7):
            last_month = dt.month
            x = grid_x0 + w_idx * step
            y = grid_y0 - 6
            month_labels.append(
                f'<text x="{x}" y="{y}" font-family="Tahoma, Arial, sans-serif" '
                f'font-size="10" fill="#000000">{dt.strftime("%b")}</text>'
            )

    # Generate day-of-week labels
    day_labels = []
    for d_idx, label in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        y = grid_y0 + d_idx * step + cell_size - 2
        day_labels.append(
            f'<text x="{grid_x0 - 6}" y="{y}" text-anchor="end" '
            f'font-family="Tahoma, Arial, sans-serif" font-size="9" '
            f'fill="#333333">{label}</text>'
        )

    # Generate square contribution cells
    cells = []
    for w_idx, week in enumerate(weeks):
        for d_idx, day in enumerate(week["contributionDays"]):
            count = day["contributionCount"]
            date_str = day["date"]
            color = get_xp_color(count)
            x = grid_x0 + w_idx * step
            y = grid_y0 + d_idx * step
            cells.append(
                f'<rect x="{x}" y="{y}" width="{cell_size}" height="{cell_size}" '
                f'fill="{color}" stroke="#7F9DB9" stroke-width="0.6">'
                f"<title>{count} contributions on {date_str}</title></rect>"
            )

    # Legend squares
    legend_colors = ["#FFFFFF", "#9BE9A8", "#40C463", "#30A14E", "#216E39"]
    legend_y = grid_y0 + grid_height + 10
    legend_right = grid_x0 + grid_width
    legend_items = [
        f'<text x="{legend_right - len(legend_colors) * 14 - 28}" '
        f'y="{legend_y + 9}" text-anchor="end" font-family="Tahoma, Arial, sans-serif" '
        f'font-size="9" fill="#333333">Less</text>'
    ]
    for i, color in enumerate(legend_colors):
        lx = legend_right - (len(legend_colors) - i) * 14 - 22
        legend_items.append(
            f'<rect x="{lx}" y="{legend_y}" width="10" height="10" '
            f'fill="{color}" stroke="#7F9DB9" stroke-width="0.6"/>'
        )
    legend_items.append(
        f'<text x="{legend_right}" y="{legend_y + 9}" text-anchor="end" '
        f'font-family="Tahoma, Arial, sans-serif" font-size="9" fill="#333333">More</text>'
    )

    # Window coordinates
    wx = outer_pad
    wy = outer_pad
    btn_y = wy + 5
    btn_size = 18
    close_x = wx + window_width - border_width - 22
    max_x = close_x - 21
    min_x = max_x - 21

    logo_b64 = load_logo_base64(LOGO_FILE)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{svg_width}" height="{svg_height}" viewBox="0 0 {svg_width} {svg_height}">
  <defs>
    <!-- XP Luna Blue Titlebar Gradient -->
    <linearGradient id="xpTitlebar" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#0997FF"/>
      <stop offset="8%" stop-color="#0053EE"/>
      <stop offset="40%" stop-color="#0050EE"/>
      <stop offset="88%" stop-color="#06F"/>
      <stop offset="100%" stop-color="#003DD7"/>
    </linearGradient>
    <!-- XP Close Button Gradient -->
    <linearGradient id="xpCloseBtn" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#E97E67"/>
      <stop offset="100%" stop-color="#C9331B"/>
    </linearGradient>
    <!-- XP Min/Max Button Gradient -->
    <linearGradient id="xpCtrlBtn" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#3C8DF5"/>
      <stop offset="100%" stop-color="#0F54C7"/>
    </linearGradient>
    <!-- Soft Drop Shadow -->
    <filter id="winShadow" x="-5%" y="-5%" width="112%" height="115%">
      <feDropShadow dx="2" dy="3" stdDeviation="3" flood-color="#000000" flood-opacity="0.28"/>
    </filter>
  </defs>

  <!-- Main XP Window Frame -->
  <g filter="url(#winShadow)">
    <!-- Outer Blue Border -->
    <rect x="{wx}" y="{wy}" width="{window_width}" height="{window_height}"
          rx="6" ry="6" fill="#0054E3" stroke="#0038A8" stroke-width="1"/>

    <!-- Inner Classic Beige/Grey Content Area -->
    <rect x="{wx + border_width}" y="{wy + titlebar_height}"
          width="{content_width}" height="{content_height}"
          fill="#ECE9D8"/>

    <!-- Titlebar Gradient Overlay -->
    <path d="M {wx + 1} {wy + 6}
             Q {wx + 1} {wy + 1} {wx + 6} {wy + 1}
             L {wx + window_width - 6} {wy + 1}
             Q {wx + window_width - 1} {wy + 1} {wx + window_width - 1} {wy + 6}
             L {wx + window_width - 1} {wy + titlebar_height}
             L {wx + 1} {wy + titlebar_height} Z"
          fill="url(#xpTitlebar)"/>

    <!-- Windows XP Logo Image -->
    <image x="{wx + 7}" y="{wy + 6}" width="16" height="16"
           href="data:image/png;base64,{logo_b64}"/>

    <!-- Window Title -->
    <text x="{wx + 28}" y="{wy + 18}" font-family="Tahoma, Arial, sans-serif"
          font-size="12" font-weight="bold" fill="#FFFFFF"
          style="text-shadow: 1px 1px #002D96;">{username} - GitHub Contributions.exe</text>

    <!-- Minimize Button -->
    <rect x="{min_x}" y="{btn_y}" width="{btn_size}" height="{btn_size}" rx="2" fill="url(#xpCtrlBtn)" stroke="#FFFFFF" stroke-width="0.9"/>
    <line x1="{min_x + 4}" y1="{btn_y + 13}" x2="{min_x + 12}" y2="{btn_y + 13}" stroke="#FFFFFF" stroke-width="2"/>

    <!-- Maximize Button -->
    <rect x="{max_x}" y="{btn_y}" width="{btn_size}" height="{btn_size}" rx="2" fill="url(#xpCtrlBtn)" stroke="#FFFFFF" stroke-width="0.9"/>
    <rect x="{max_x + 4}" y="{btn_y + 4}" width="10" height="9" fill="none" stroke="#FFFFFF" stroke-width="1.5"/>
    <line x1="{max_x + 4}" y1="{btn_y + 5}" x2="{max_x + 14}" y2="{btn_y + 5}" stroke="#FFFFFF" stroke-width="2"/>

    <!-- Close Button -->
    <rect x="{close_x}" y="{btn_y}" width="{btn_size}" height="{btn_size}" rx="2" fill="url(#xpCloseBtn)" stroke="#FFFFFF" stroke-width="0.9"/>
    <line x1="{close_x + 5}" y1="{btn_y + 5}" x2="{close_x + 13}" y2="{btn_y + 13}" stroke="#FFFFFF" stroke-width="2"/>
    <line x1="{close_x + 13}" y1="{btn_y + 5}" x2="{close_x + 5}" y2="{btn_y + 13}" stroke="#FFFFFF" stroke-width="2"/>

    <!-- Inset White Grid Panel -->
    <rect x="{grid_x0 - 4}" y="{grid_y0 - 4}" width="{grid_width + 8}" height="{grid_height + 8}"
          fill="#F7F6F0" stroke="#ACA899" stroke-width="1"/>

    <!-- Labels & Cells -->
    {"".join(month_labels)}
    {"".join(day_labels)}
    {"".join(cells)}

    <!-- Total Contributions Text -->
    <text x="{grid_x0}" y="{legend_y + 9}" font-family="Tahoma, Arial, sans-serif"
          font-size="10" fill="#000000">{total} contributions in the last year</text>

    <!-- Legend -->
    {"".join(legend_items)}
  </g>
</svg>
"""


def main() -> None:
    calendar = fetch_contributions(
        USERNAME, GITHUB_TOKEN, os.environ.get("GITHUB_FALLBACK_TOKEN", "")
    )
    svg = build_svg(calendar, USERNAME)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"Wrote {OUTPUT_FILE} ({calendar['totalContributions']} contributions)")


if __name__ == "__main__":
    main()
