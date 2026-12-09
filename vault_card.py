#!/usr/bin/env python3
"""Guild Vault weekly share card — 1080x1080.
Renders ONE guild's vault state: goal + progress bar, dormancy clock,
fundraise line priced in live gated medians. Zero hand-editing:
guild record comes from guilds.json (or --sample for the design proof)."""
import json, os, sys, datetime, argparse
from PIL import Image, ImageDraw, ImageFont

DATA = os.path.expanduser('~/mscw-ticker-data/data.json')
GUILDS = os.path.expanduser('~/mscw-guilds/guilds.json')
OUT = '/home/ubuntu/mscw-ticker/vault_card.png'
FONT = '/usr/share/fonts/truetype/dejavu'
BG = (10, 13, 19); PANEL = (19, 24, 36); LINE = (35, 43, 61)
TXT = (232, 235, 242); DIM = (147, 160, 184); FAINT = (93, 106, 130)
GOLD = (255, 201, 77); GOLD2 = (230, 168, 23); GREEN = (61, 220, 132); RED = (255, 92, 92)

def f(sz, bold=False):
    return ImageFont.truetype(f'{FONT}/{"DejaVuSans-Bold" if bold else "DejaVuSans"}.ttf', sz)

def full(n): return f'{int(n):,}'
def fm(n):
    if n >= 1e6: return f'{n/1e6:.1f}'.rstrip('.0') + 'M'
    if n >= 1e3: return f'{n/1e3:.0f}k'
    return str(int(n))

ap = argparse.ArgumentParser()
ap.add_argument('--guild', help='guild name in guilds.json')
ap.add_argument('--sample', action='store_true', help='render the design proof (fictional guild, labeled)')
args = ap.parse_args()

if args.sample:
    g = {'name': 'SAMPLE GUILD (design proof — not real)', 'master': 'SampleGM', 'members': 34, 'capacity': 50,
         'goal': 'expand to cap 100', 'goal_cost': 6_750_000, 'raised': 2_412_500,
         'last_active': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'recruiting': 'yes'}
else:
    gj = json.load(open(GUILDS))
    g = next((x for x in gj['guilds'] if x['name'].lower() == (args.guild or '').lower()), None)
    if not g:
        print('NO SUCH GUILD in guilds.json — use --sample for the design proof'); sys.exit(1)

d = json.load(open(DATA))
pool = [i for i in d['items'] if i.get('median') and i['median'] <= 1e8]
medians = []
for minN in (3, 2, 1):
    cand = sorted([i for i in pool if (i.get('samples') or 0) >= minN], key=lambda i: -(i.get('settled_all') or 0))
    if len(cand) >= 3 or minN == 1:
        medians = cand[:3]
        break

W = H = 1080
img = Image.new('RGB', (W, H), BG)
dr = ImageDraw.Draw(img)
now = datetime.datetime.now(datetime.timezone.utc)

# frame
dr.rounded_rectangle([24, 24, W - 24, H - 24], radius=22, fill=PANEL, outline=LINE, width=2)
dr.rounded_rectangle([24, 24, W - 24, 150], radius=22, fill=(24, 30, 44))
dr.rectangle([24, 120, W - 24, 150], fill=(24, 30, 44))
dr.text((56, 52), 'MSCW GUILD VAULT', font=f(30, True), fill=GOLD)
dtxt = now.strftime('%b %d, %Y').upper()
dr.text((W - 56 - dr.textlength(dtxt, font=f(18, True)), 62), dtxt, font=f(18, True), fill=DIM)
dr.text((56, 96), 'weekly guild report · maplestory classic world', font=f(15), fill=DIM)

# guild name + meta (shrink long names instead of clipping)
nsz = 44
while dr.textlength(g['name'], font=f(nsz, True)) > W - 112 and nsz > 26:
    nsz -= 2
dr.text((56, 186), g['name'], font=f(nsz, True), fill=TXT)
meta = f"GM {g.get('master','?')} · {g.get('members','?')}/{g.get('capacity','?')} members" + \
       (' · RECRUITING' if g.get('recruiting') == 'yes' else '')
dr.text((56, 246), meta, font=f(19), fill=DIM)

# vault block
dr.text((56, 320), 'VAULT', font=f(16, True), fill=GOLD)
goal = g.get('goal', 'no goal set')
cost = g.get('goal_cost') or 0
raised = g.get('raised') or 0
dr.text((56, 348), f"Goal: {goal}" + (f" — {full(cost)} mesos" if cost else ''), font=f(24, True), fill=TXT)
if cost:
    pct = min(100, raised / cost * 100)
    dr.text((56, 396), f"{full(raised)} raised", font=f(20), fill=GREEN)
    dr.text((W - 56 - dr.textlength(f"{full(cost - raised)} still needed", font=f(20)), 396), f"{full(cost - raised)} still needed", font=f(20), fill=DIM)
    dr.rounded_rectangle([56, 436, W - 56, 470], radius=17, fill=(14, 18, 26), outline=LINE)
    if pct > 0:
        dr.rounded_rectangle([56, 436, 56 + (W - 112) * pct / 100, 470], radius=17, fill=GOLD2)
    dr.text((56, 486), f"{pct:.0f}% of the way there — the gap is public. Members see what's missing.", font=f(16), fill=DIM)
else:
    dr.text((56, 396), 'No vault goal set yet — the ladder starts at 500k and never stops.', font=f(18), fill=DIM)

# dormancy clock
dr.line([(56, 560), (W - 56, 560)], fill=LINE, width=2)
dr.text((56, 586), 'DEATH CLOCK', font=f(16, True), fill=RED)
cap = g.get('capacity') or 20
window = 30 if cap <= 20 else 60
last = g.get('last_active')
if last:
    try:
        la = datetime.datetime.fromisoformat(last)
        days = window - (now - la).days
        line = f"{days} days left before dormancy renames this guild — the name is never restored." if days > 0 \
               else "DORMANCY WINDOW PASSED — name at risk right now."
        col = GREEN if days > window // 2 else (GOLD if days > 7 else RED)
    except Exception:
        line, col = f"Dormancy window: {window} days without a Lv.25+ login.", DIM
else:
    line, col = f"Dormancy window: {window} days without a Lv.25+ login (cap {cap}).", DIM
dr.text((56, 614), line, font=f(20, True), fill=col)

# fundraise line from live medians
dr.line([(56, 680), (W - 56, 680)], fill=LINE, width=2)
dr.text((56, 706), 'FUNDRAISE AT TODAY\'S MEDIANS', font=f(16, True), fill=GOLD)
y = 742
if cost and medians:
    need = max(0, cost - raised)
    for m in medians:
        u = need / m['median']
        txt = f"{m['name']}: {full(u)}× at {full(m['median'])} (n={m.get('samples')})" if u >= 1 \
              else f"{m['name']}: 1 unit = {1/u:.2f}× the gap"
        dr.text((56, y), txt, font=f(19), fill=TXT)
        y += 34
    dr.text((56, y + 6), 'live sample-gated medians · mscw-ticker.vercel.app', font=f(14), fill=FAINT)
else:
    dr.text((56, y), 'No priced goal yet — set one and this card tells the guild what to farm.', font=f(18), fill=DIM)

# footer
dr.line([(56, H - 130), (W - 56, H - 130)], fill=LINE, width=2)
dr.text((56, H - 104), 'mscw-guilds.vercel.app — free forever · no RMT · not affiliated with Nexon', font=f(16), fill=DIM)
dr.text((56, H - 76), 'Guild facts: Nexon patch notes Dec 8 2026. Medians are observed listing statistics, not offers.', font=f(14), fill=FAINT)
if args.sample:
    dr.rectangle([0, H - 34, W, H], fill=RED)
    dr.text((W // 2 - dr.textlength('SAMPLE — NOT A REAL GUILD', font=f(18, True)) // 2, H - 28),
            'SAMPLE — NOT A REAL GUILD', font=f(18, True), fill=(20, 8, 8))

img.save(OUT, optimize=True)
print('saved', OUT, os.path.getsize(OUT), 'bytes')
