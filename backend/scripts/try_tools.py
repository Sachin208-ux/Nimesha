"""Run Investigator tools on a planet host, binary and Indian discovery."""

from agents.tools.catalog_tools import TOOLS

CASES = [
    (
        "Kepler-10",
        {
            "mission": "Kepler",
            "period_days": 0.8375,
            "depth_ppm": 186,
        },
    ),
    (
        "Kepler-16",
        {
            "mission": "Kepler",
            "period_days": 41.075,
            "depth_ppm": 100000,
        },
    ),
    (
        "TOI-4603",
        {
            "mission": "TESS",
            "period_days": 7.2455,
            "depth_ppm": 1108,
        },
    ),
]


if __name__ == "__main__":
    for star, candidate in CASES:
        print(f"\n=== {star} (P={candidate['period_days']} d) ===")
        for name, tool in TOOLS.items():
            result = tool(star, candidate)
            status = "ok  " if result["ok"] else "FAIL"
            print(
                f"  [{status}] {name}: "
                f"{result['finding']}"
            )
