"""Research library router (public, no sign-in needed).

Published papers that the implemented code is based on, each with a link to
the paper and the repository file that uses it. Citations were checked
against arXiv and OpenAlex. ``abstract`` is a one-line note in our own words
on how AlphaMind uses the paper, not the paper's abstract.
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query

router = APIRouter()

_PAPERS: List[Dict[str, Any]] = [
    {
        "id": "1",
        "title": "Continuous control with deep reinforcement learning",
        "authors": [
            "Timothy P. Lillicrap",
            "Jonathan J. Hunt",
            "Alexander Pritzel",
            "et al.",
        ],
        "abstract": "Introduces DDPG, an actor-critic method for continuous actions. AlphaMind's rl_agent strategy uses it to choose portfolio weights.",
        "category": "Reinforcement Learning",
        "year": 2015,
        "url": "https://arxiv.org/abs/1509.02971",
        "usedIn": "code/ai_models/agents/ddpg.py",
    },
    {
        "id": "2",
        "title": "Proximal Policy Optimization Algorithms",
        "authors": [
            "John Schulman",
            "Filip Wolski",
            "Prafulla Dhariwal",
            "Alec Radford",
            "Oleg Klimov",
        ],
        "abstract": "Introduces PPO, a policy-gradient method with a clipped objective. Offered for rl_agent on simulated prices through Stable-Baselines3.",
        "category": "Reinforcement Learning",
        "year": 2017,
        "url": "https://arxiv.org/abs/1707.06347",
        "usedIn": "code/ai_models/agents/ppo.py",
    },
    {
        "id": "3",
        "title": "Attention Is All You Need",
        "authors": ["Ashish Vaswani", "Noam Shazeer", "Niki Parmar", "et al."],
        "abstract": "Introduces the Transformer. The ml_alpha strategy trains a small Transformer on daily returns and trades its next-day forecast.",
        "category": "Forecasting",
        "year": 2017,
        "url": "https://arxiv.org/abs/1706.03762",
        "usedIn": "code/ai_models/forecasting/transformer.py",
    },
    {
        "id": "4",
        "title": "Returns to Buying Winners and Selling Losers: Implications for Stock Market Efficiency",
        "authors": ["Narasimhan Jegadeesh", "Sheridan Titman"],
        "abstract": "Documents the momentum effect in US stocks. AlphaMind's momentum rule is a simple single-asset version of the idea.",
        "category": "Strategies",
        "year": 1993,
        "url": "https://doi.org/10.1111/j.1540-6261.1993.tb04702.x",
        "usedIn": "code/backend/app/services/backtest_runner.py",
    },
    {
        "id": "5",
        "title": "Spectra of some self-exciting and mutually exciting point processes",
        "authors": ["Alan G. Hawkes"],
        "abstract": "Defines the Hawkes self-exciting process. Used in the liquidity-forecasting research module (not connected to live data).",
        "category": "Market Microstructure",
        "year": 1971,
        "url": "https://doi.org/10.1093/biomet/58.1.83",
        "usedIn": "code/backend/execution/liquidity_forecasting.py",
    },
    {
        "id": "6",
        "title": "The Sharpe Ratio",
        "authors": ["William F. Sharpe"],
        "abstract": "Defines the Sharpe ratio. Every Sharpe figure in AlphaMind uses this definition with a 0% risk-free rate.",
        "category": "Risk Metrics",
        "year": 1994,
        "url": "https://doi.org/10.3905/jpm.1994.409501",
        "usedIn": "code/backend/app/services/metrics.py",
    },
    {
        "id": "7",
        "title": "Performance Measurement in a Downside Risk Framework",
        "authors": ["Frank A. Sortino", "Lee N. Price"],
        "abstract": "Introduces the Sortino ratio, which penalises only downside volatility. Used for every Sortino figure in AlphaMind.",
        "category": "Risk Metrics",
        "year": 1994,
        "url": "https://doi.org/10.3905/joi.3.3.59",
        "usedIn": "code/backend/app/services/metrics.py",
    },
]


@router.get("/papers")
async def list_papers(
    category: Optional[str] = Query(default=None),
) -> List[Dict[str, Any]]:
    """Return research papers, optionally filtered by category."""
    if category:
        return [p for p in _PAPERS if p["category"].lower() == category.lower()]
    return _PAPERS


@router.get("/papers/{paper_id}")
async def get_paper(paper_id: str) -> Dict[str, Any]:
    """Return a single research paper by ID."""
    for paper in _PAPERS:
        if paper["id"] == paper_id:
            return paper
    raise HTTPException(status_code=404, detail="Paper not found")
