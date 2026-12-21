"""
Apriori algorithm implemented from scratch (Member 3 - Apriori Engineer).

Pipeline:
    1. build_baskets()          -> one-hot basket matrix (invoice x product) from the star schema
    2. apriori()                -> frequent itemsets with support (level-wise, join + prune)
    3. generate_rules()         -> association rules with support, confidence, lift, leverage, conviction

Only numpy and pandas are used for the algorithm itself; mlxtend is used in the
notebook only to verify that our results are identical.
"""

from itertools import combinations
import time

import numpy as np
import pandas as pd

# Stock codes that are not real products (fees, postage, manual adjustments).
# They would otherwise dominate the rules (e.g. POSTAGE appears in many baskets).
NON_PRODUCT_CODES = {
    "POST", "DOT", "M", "D", "C2", "CRUK", "PADS", "BANK CHARGES",
    "AMAZONFEE", "ADJUST", "ADJUST2", "S", "B", "TEST001", "TEST002",
}


# ---------------------------------------------------------------------------
# 1. Data preparation: star schema -> transactions
# ---------------------------------------------------------------------------
def clean_fact_sales(fact: pd.DataFrame, dim_product: pd.DataFrame) -> pd.DataFrame:
    """Keep only valid sales lines of real products and attach the product description."""
    df = fact.copy()
    df["InvoiceNo"] = df["InvoiceNo"].astype(str)

    df = df[~df["InvoiceNo"].str.startswith("C")]          # cancelled invoices
    df = df[(df["Quantity"] > 0) & (df["UnitPrice"] > 0)]  # returns / free items

    prod = dim_product.copy()
    prod["StockCode"] = prod["StockCode"].astype(str).str.upper().str.strip()
    prod["Description"] = prod["Description"].astype(str).str.strip()
    is_fee = prod["StockCode"].isin(NON_PRODUCT_CODES) | prod["StockCode"].str.startswith("GIFT_")
    prod = prod[~is_fee]

    return df.merge(prod[["ProductKey", "StockCode", "Description"]], on="ProductKey", how="inner")


def build_baskets(sales: pd.DataFrame, item_col: str = "Description") -> pd.DataFrame:
    """One-hot encoded basket matrix: rows = invoices, columns = items, values = bool."""
    pairs = sales[["InvoiceNo", item_col]].drop_duplicates()
    basket = pd.crosstab(pairs["InvoiceNo"], pairs[item_col]).astype(bool)
    basket.columns.name = None
    return basket


# ---------------------------------------------------------------------------
# 2. Apriori: frequent itemset mining
# ---------------------------------------------------------------------------
def _generate_candidates(prev_frequent: list[tuple], k: int) -> list[tuple]:
    """
    Apriori-gen.
    JOIN : merge two (k-1)-itemsets that share the same first k-2 items.
    PRUNE: drop a candidate if any of its (k-1)-subsets is not frequent
           (Apriori property: every subset of a frequent itemset is frequent).
    """
    prev_set = set(prev_frequent)
    prev_sorted = sorted(prev_frequent)
    candidates = []
    for i in range(len(prev_sorted)):
        for j in range(i + 1, len(prev_sorted)):
            a, b = prev_sorted[i], prev_sorted[j]
            if a[:k - 2] != b[:k - 2]:
                break  # sorted list -> no more items share this prefix
            cand = a + (b[-1],)
            if all(sub in prev_set for sub in combinations(cand, k - 1)):
                candidates.append(cand)
    return candidates


def _count_support(X: np.ndarray, candidates: list[tuple]) -> np.ndarray:
    """
    One database scan per level: count how many transactions contain each candidate.
    Candidates that share a (k-1) prefix are counted together for speed.
    """
    counts = np.empty(len(candidates), dtype=np.int64)
    groups: dict[tuple, list[int]] = {}
    for idx, cand in enumerate(candidates):
        groups.setdefault(cand[:-1], []).append(idx)

    for prefix, idxs in groups.items():
        prefix_rows = X[:, list(prefix)].all(axis=1)             # transactions containing the prefix
        last_items = [candidates[i][-1] for i in idxs]
        counts[idxs] = X[prefix_rows][:, last_items].sum(axis=0)  # ... and the last item
    return counts


def apriori(basket: pd.DataFrame, min_support: float, max_len: int | None = None,
            verbose: bool = False) -> pd.DataFrame:
    """
    Level-wise Apriori.

    Parameters
    ----------
    basket      : bool DataFrame (transactions x items)
    min_support : minimum fraction of transactions that must contain the itemset
    max_len     : maximum itemset size (None = no limit)

    Returns DataFrame with columns: support, itemsets (frozenset), length
    """
    n_trans = len(basket)
    min_count = int(np.ceil(min_support * n_trans))

    # L1: frequent single items
    item_counts = basket.sum(axis=0).to_numpy()
    keep = np.where(item_counts >= min_count)[0]
    names = basket.columns[keep].to_numpy()
    X = basket.iloc[:, keep].to_numpy(dtype=bool)   # only frequent items are needed later

    results = [((i,), item_counts[keep[i]]) for i in range(len(keep))]
    frequent = [(i,) for i in range(len(keep))]
    if verbose:
        print(f"k=1: {len(frequent)} frequent items")

    k = 2
    while frequent and (max_len is None or k <= max_len):
        candidates = _generate_candidates(frequent, k)
        if not candidates:
            break
        counts = _count_support(X, candidates)
        frequent = [c for c, n in zip(candidates, counts) if n >= min_count]
        results.extend((c, n) for c, n in zip(candidates, counts) if n >= min_count)
        if verbose:
            print(f"k={k}: {len(candidates)} candidates -> {len(frequent)} frequent")
        k += 1

    out = pd.DataFrame({
        "support": [n / n_trans for _, n in results],
        "itemsets": [frozenset(names[list(c)]) for c, _ in results],
    })
    out["length"] = out["itemsets"].apply(len)
    return out.sort_values("support", ascending=False).reset_index(drop=True)


# ---------------------------------------------------------------------------
# 3. Association rules
# ---------------------------------------------------------------------------
def generate_rules(freq_itemsets: pd.DataFrame, min_confidence: float = 0.5) -> pd.DataFrame:
    """
    For every frequent itemset I (|I| >= 2) and every non-empty proper subset A:
        rule A -> C with C = I \\ A
        support    = sup(I)
        confidence = sup(I) / sup(A)
        lift       = confidence / sup(C)
        leverage   = sup(I) - sup(A) * sup(C)
        conviction = (1 - sup(C)) / (1 - confidence)
    All subsets of a frequent itemset are frequent, so their supports are already known.
    """
    sup = dict(zip(freq_itemsets["itemsets"], freq_itemsets["support"]))
    rows = []
    for itemset, s_ac in sup.items():
        if len(itemset) < 2:
            continue
        for r in range(1, len(itemset)):
            for ante in combinations(itemset, r):
                ante = frozenset(ante)
                cons = itemset - ante
                conf = s_ac / sup[ante]
                if conf < min_confidence:
                    continue
                s_c = sup[cons]
                rows.append({
                    "antecedents": ante,
                    "consequents": cons,
                    "antecedent support": sup[ante],
                    "consequent support": s_c,
                    "support": s_ac,
                    "confidence": conf,
                    "lift": conf / s_c,
                    "leverage": s_ac - sup[ante] * s_c,
                    "conviction": np.inf if conf == 1 else (1 - s_c) / (1 - conf),
                })
    cols = ["antecedents", "consequents", "antecedent support", "consequent support",
            "support", "confidence", "lift", "leverage", "conviction"]
    rules = pd.DataFrame(rows, columns=cols)
    return rules.sort_values(["lift", "confidence"], ascending=False).reset_index(drop=True)


def run_apriori(basket, min_support, min_confidence, max_len=None):
    """Convenience wrapper that also measures runtime (used in the threshold experiments)."""
    t0 = time.perf_counter()
    fi = apriori(basket, min_support, max_len=max_len)
    t1 = time.perf_counter()
    rules = generate_rules(fi, min_confidence)
    t2 = time.perf_counter()
    return fi, rules, {"itemset_time_s": t1 - t0, "rule_time_s": t2 - t1, "total_time_s": t2 - t0}


def fmt(itemset) -> str:
    """frozenset -> readable string for tables/CSV."""
    return ", ".join(sorted(itemset))
