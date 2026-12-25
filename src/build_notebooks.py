"""Write and execute the two notebooks. They read saved results and small tables; the logic stays in src/cartleaks."""
import nbformat as nbf
from nbclient import NotebookClient

from cartleaks.config import ROOT

MD, PY = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
SETUP = ("import sys; sys.path.insert(0, '../src')\nimport json\nimport pandas as pd\nfrom IPython.display import Image\n"
         "from cartleaks import config as c, stats\npd.set_option('display.precision', 4)\n"
         "r = json.loads((c.REPORTS / 'results.json').read_text(encoding='utf-8'))\nT = lambda k: pd.DataFrame(r[k])")
FIG = "Image(str(c.FIGURES / '{}.png'), width=820)"

QUALITY = [
    MD("# 1. Data quality and the October–November split\n\nWhich days can be trusted, and did conversion change because of what people viewed or how they converted?"),
    PY(SETUP),
    MD("## Can the cart event be trusted?\n\nFor each day: of the products bought, what share had a cart logged first? A complete log would sit near 100%."),
    PY("daily = pd.read_csv(c.REPORTS / 'tableau' / 'daily.csv')\ndaily.groupby('period').agg(days=('day', 'count'), lowest=('cart_coverage', 'min'), highest=('cart_coverage', 'max'),\n"
       "                            carted=('carted', 'sum'), bought=('bought', 'sum'))"),
    PY(FIG.format("tracking_break")),
    MD("Coverage jumps overnight on 8 November while purchases stay level. That is a change in logging or checkout, not in shoppers. The clean window is 8–13 and 18–30 November."),
    MD("## What do the other checks affect?"),
    PY("display(pd.DataFrame(r['quality']['totals_by_type']), pd.DataFrame(r['quality']['volume_checks']).T, pd.DataFrame(r['quality']['purchase_history_checks']))"),
    MD("## Do the choices matter?\n\nThe pattern (cheaper products leak more) holds in every row. The level moves only when broken days are included."),
    PY("T('sensitivity')"),
    MD("## Splitting the change into mix and rate\n\nUses purchases by any path, which the logging change does not touch. Recomputed here from the extract to show it matches the saved result."),
    PY("m = pd.read_csv(c.REPORTS / 'tableau' / 'month_segment.csv')\nm['seg'] = m.main_category + ' | ' + m.price_band\n"
       "parts, totals = stats.decompose(m[m.month == 'october'], m[m.month == 'november'], 'seg', 'bought', 'viewed')\n"
       "assert abs(totals['rate'] - r['decomposition']['totals']['rate']) < 1e-9\ntotals"),
    PY(FIG.format("waterfall")),
    MD("Almost all of the fall is within category and price band. It overlaps the run-up to the sale season, so it is not evidence that the product got worse."),
]
SIZING = [
    MD("# 2. Sizing the opportunity and the experiment\n\nWho leaks, what the reachable part is worth, and how many shoppers a test needs."),
    PY(SETUP),
    MD("## Who leaks?\n\nIntervals resample users, because one user's carts are not independent."),
    PY("s = T('segments'); s[s.dimension.isin(['user_type', 'price_band', 'brand_tier'])][['dimension', 'segment', 'n_carted', 'rate', 'lo', 'hi']]"),
    PY("T('gaps')"),
    MD("**Is it price, or product type?** Each cart is ranked by price within its own product type (`category_id`). If price itself were the problem, completion would fall from quartile 1 to 4."),
    PY("T('price_within_category').pivot(index='main_category', columns='price_quartile', values='cart_to_purchase')"),
    MD("The other way round: `expected` is what each price band would complete at if every cart had the average rate of its product type."),
    PY("T('price_and_type')"),
    MD("**Does the shopper gap survive within category?** Yes, for past buyers, everywhere."),
    PY("u = T('user_type_within_category').groupby(['main_category', 'user_type'])[['carted', 'bought']].sum()\nu = u[u.carted >= 300]\n(u.bought / u.carted).unstack().dropna()"),
    MD("## What happens after the cart?"),
    PY("display(T('time_to_purchase'), T('abandoned_value'), T('return_opportunity').T)"),
    MD("A return is a view of any product. What did returning shoppers look at, and how often do shoppers without a cart return?"),
    PY("display(T('return_content'), T('return_comparison'))"),
    MD("## Scenarios\n\n`value_per_week = returned and did not buy x share won back x 7/6 x average price of purchases returners make`. The shares are assumptions."),
    PY("T('scenarios')"),
    MD("## Sample size\n\nBaseline measured from shoppers who came back. Weeks of traffic uses the measured, peak-season rate."),
    PY("e = r['experiment']\nprint(f\"Baseline {e['baseline']:.4f}, eligible per week {e['eligible_per_week']:,.0f}\")\npd.DataFrame(e['sizes'])"),
    PY("lifts = [0.02, 0.03, 0.04, 0.05, 0.075, 0.10, 0.15]\npd.DataFrame({'relative_lift': lifts, 'n_per_arm': [stats.n_per_arm(e['baseline'], x) for x in lifts]})"),
    MD("Two weeks of traffic would give about 68,600 users per group, enough to detect a lift of roughly 3.3%. The plan is powered for 5% to leave room for a normal, quieter month."),
]

if __name__ == "__main__":
    for name, cells in {"01_data_quality_and_decomposition": QUALITY, "02_sizing_and_experiment_power": SIZING}.items():
        nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}})
        for i, cell in enumerate(nb.cells):
            cell["id"] = f"cell-{i:02d}"
        path = ROOT / "notebooks" / f"{name}.ipynb"
        NotebookClient(nb, timeout=120, record_timing=False, resources={"metadata": {"path": str(path.parent)}}).execute()
        nbf.write(nb, path)
        print("Executed", path.name)
