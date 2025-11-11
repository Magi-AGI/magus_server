from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Dict, Tuple, Any
import re
import threading


@dataclass
class Goal:
    name: str
    priority: float
    weight: float


@dataclass
class Modulator:
    name: str
    value: float


@dataclass
class Candidate:
    name: str
    expected_utility: Optional[float] = None
    goal_satisfactions: Optional[Dict[str, float]] = None


@dataclass
class ScoreItem:
    name: str
    score: float


class MagusEngine:
    """
    Lightweight MAGUS engine adapter.

    MVP implementation computes base utility in Python and applies MAGUS-like modulators
    (as specified in metta-magus/Milestone_3/core/scoring-v2.metta) to produce a final score.

    The design mirrors naming in MAGUS M3 scoring so we can wire in full MeTTa
    evaluation in a later iteration without changing the external API.
    """

    # Parameters aligned with scoring-v2.metta (base + multiplier * value)
    _MODULATOR_PARAMS: Dict[str, Tuple[float, float]] = {
        "arousal": (0.8, 0.4),       # 0.8 .. 1.2
        "pleasure": (0.9, 0.2),      # 0.9 .. 1.1
        "dominance": (0.85, 0.3),    # 0.85 .. 1.15
        "focus": (0.7, 0.6),         # 0.7 .. 1.3
        "resolution": (0.75, 0.5),   # 0.75 .. 1.25
        "exteroception": (0.8, 0.4), # 0.8 .. 1.2
    }

    def __init__(self, use_metta: bool = False) -> None:
        self.use_metta = use_metta
        self._metta_ready = False
        self._metta = None  # type: ignore
        self._metta_lock = threading.Lock()

        if self.use_metta:
            # Deferred import/initialization so environments without Hyperon still run.
            try:
                self._init_metta()
            except Exception:
                # Fall back gracefully to pure-Python scoring.
                self.use_metta = False

    # ----- Public API -----
    def score_candidates(
        self,
        candidates: List[Candidate],
        goals: List[Goal],
        modulators: Optional[List[Modulator]] = None,
        timestamp: Optional[float] = None,
    ) -> Tuple[List[ScoreItem], ScoreItem]:
        """
        Score candidate actions and return per-candidate scores and the argmax.

        If `expected_utility` is not provided for a candidate but `goal_satisfactions`
        is, compute base utility as a weighted aggregation across goals.
        """
        if modulators is None:
            modulators = []

        if self.use_metta and self._metta_ready:
            try:
                scores = self._score_with_metta(candidates, goals, modulators, timestamp)
            except Exception:
                # Fallback to Python if MeTTa fails
                scores = self._score_with_python(candidates, goals, modulators)
        else:
            scores = self._score_with_python(candidates, goals, modulators)

        # Argmax (stable: first occurrence on ties)
        best = max(scores, key=lambda s: s.score) if scores else ScoreItem(name="", score=0.0)
        return scores, best

    # ----- Internals -----
    def _compute_base_utility(self, cand: Candidate, goals: List[Goal]) -> float:
        # Prefer explicit expected utility if provided
        if cand.expected_utility is not None:
            return float(self._clamp01(cand.expected_utility))

        # Otherwise, aggregate from per-goal satisfactions
        gs = cand.goal_satisfactions or {}
        acc = 0.0
        total_weight = 0.0
        for g in goals:
            w = float(self._clamp01(g.weight))
            # In MVP we treat priority as a mild multiplier on weight
            # to bias toward higher-priority goals.
            priority = float(self._clamp01(g.priority))
            eff_w = w * (0.5 + 0.5 * priority)  # 0.5..1.0 of w depending on priority
            v = float(self._clamp01(gs.get(g.name, 0.0)))
            acc += eff_w * v
            total_weight += eff_w

        if total_weight <= 1e-9:
            return 0.0

        # Normalize into [0,1]
        return float(self._clamp01(acc / max(total_weight, 1e-9)))

    def _apply_modulators(self, score: float, modulators: List[Modulator]) -> float:
        if not modulators:
            return float(self._clamp01(score))

        result = float(score)
        for m in modulators:
            base, mult = self._MODULATOR_PARAMS.get(m.name, (1.0, 0.0))
            effect = float(base + mult * float(self._clamp01(m.value)))
            result *= effect

        # Keep result in a reasonable numeric range
        return float(max(0.0, min(result, 1e6)))

    @staticmethod
    def _clamp01(x: float) -> float:
        return 0.0 if x < 0.0 else 1.0 if x > 1.0 else x

    # ----- Optional MeTTa/Hyperon wiring (not used by default) -----
    def _init_metta(self) -> None:
        """Attempt to initialize MeTTa with MAGUS basics.

        This is kept minimal and optional. Full MAGUS MeTTa pipeline can be
        integrated in a follow-up iteration by executing the M3 scoring modules
        directly and binding candidate-specific OperationAtoms for considerations.
        """
        import sys
        from pathlib import Path

        # Add MAGUS repo path for importing magus_init
        mroot = Path(__file__).resolve().parents[1] / "metta-magus"
        sys.path.insert(0, str(mroot))

        from hyperon import MeTTa  # type: ignore
        from magus_init import initialize_magus  # type: ignore

        metta = initialize_magus(MeTTa(), load_core=True, base_dir=mroot)

        # Load scoring-v2 definitions (strip internal !(load ...) lines to avoid path issues)
        core_dir = mroot / "Milestone_3" / "core"
        scoring_file = core_dir / "scoring-v2.metta"
        if scoring_file.exists():
            text = scoring_file.read_text(encoding="utf-8")
            filtered_lines = []
            for line in text.splitlines():
                if line.strip().startswith("!(load "):
                    continue
                filtered_lines.append(line)
            metta.run("\n".join(filtered_lines))

        # Small, safe sanity check. Do not fail server if Hyperon acts up.
        try:
            _ = metta.run("!(sqrt 4)")
        except Exception:
            pass

        self._metta = metta
        self._metta_ready = True

    # Python scoring path
    def _score_with_python(
        self,
        candidates: List[Candidate],
        goals: List[Goal],
        modulators: List[Modulator],
    ) -> List[ScoreItem]:
        scores: List[ScoreItem] = []
        for cand in candidates:
            base = self._compute_base_utility(cand, goals)
            final = self._apply_modulators(base, modulators)
            scores.append(ScoreItem(name=cand.name, score=float(final)))
        return scores

    # MeTTa scoring path (base utility + modulators)
    def _score_with_metta(
        self,
        candidates: List[Candidate],
        goals: List[Goal],
        modulators: List[Modulator],
        timestamp: Optional[float],
    ) -> List[ScoreItem]:
        assert self._metta is not None
        from hyperon import OperationAtom  # type: ignore

        # Build scoring context term
        ts = float(timestamp) if timestamp is not None else 0.0
        ctx_term = self._build_scoring_context(goals, modulators, ts)

        results: List[ScoreItem] = []
        with self._metta_lock:
            for cand in candidates:
                fname = self._slug_symbol(f"cand_cons_{cand.name}")

                # Bind OperationAtom that ignores context and returns expected utility
                def make_func(c: Candidate, gs: List[Goal]):
                    def f(_ctx: Any) -> float:
                        # Compute base (reuse Python for mapping goal_satisfactions if needed)
                        return float(self._compute_base_utility(c, gs))
                    return f

                self._metta.register_atom(
                    fname,
                    OperationAtom(fname, make_func(cand, goals), unwrap=True),
                )

                # considerations: (Cons (consideration base <fname>) Nil)
                considerations = f"(Cons (consideration base {fname}) Nil)"
                discouragements = "Nil"
                expr = f"!(calculate-base-utility {considerations} {discouragements} {ctx_term})"

                try:
                    val = self._metta.run(expr)
                    score = float(self._to_float(val))
                except Exception:
                    # Fallback to Python score if MeTTa fails for this candidate
                    base = self._compute_base_utility(cand, goals)
                    score = float(self._apply_modulators(base, modulators))

                results.append(ScoreItem(name=cand.name, score=score))

        return results

    # Helpers to construct MeTTa terms
    def _build_scoring_context(
        self, goals: List[Goal], modulators: List[Modulator], timestamp: float
    ) -> str:
        goals_list = self._to_cons_list([self._goal_term(g) for g in goals])
        mods_list = self._to_cons_list([self._modulator_term(m) for m in modulators])
        return f"(scoring-context {goals_list} {mods_list} {timestamp})"

    @staticmethod
    def _to_cons_list(items: List[str]) -> str:
        lst = "Nil"
        # Prepend to build in order
        for item in reversed(items):
            lst = f"(Cons {item} {lst})"
        return lst

    def _goal_term(self, g: Goal) -> str:
        name = self._slug_symbol(g.name)
        return f"(goal {name} {self._clamp01(g.priority)} {self._clamp01(g.weight)})"

    def _modulator_term(self, m: Modulator) -> str:
        name = self._slug_symbol(m.name)
        return f"(modulator {name} {self._clamp01(m.value)})"

    @staticmethod
    def _slug_symbol(name: str) -> str:
        # Lowercase, replace spaces with '-', keep letters/digits/_/- only, ensure it starts with a letter
        s = name.strip().lower().replace(" ", "-")
        s = re.sub(r"[^a-z0-9_-]", "", s)
        if not s or not s[0].isalpha():
            s = f"s_{s}"
        return s

    @staticmethod
    def _to_float(val: Any) -> float:
        # Try direct numeric
        if isinstance(val, (int, float)):
            return float(val)
        # Try single-element containers
        if isinstance(val, (list, tuple)) and val:
            inner = val[0]
            if isinstance(inner, (int, float)):
                return float(inner)
            try:
                return float(inner)  # type: ignore
            except Exception:
                pass
        # Try to parse from string
        s = str(val)
        m = re.search(r"-?\d+(?:\.\d+)?", s)
        if m:
            try:
                return float(m.group(0))
            except Exception:
                pass
        # Default
        return 0.0
