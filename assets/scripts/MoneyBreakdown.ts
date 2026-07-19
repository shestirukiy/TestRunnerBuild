import type { SpriteFrame } from 'cc';

export type MoneyBreakdownPiece = {
    amount: number;
    sprite: SpriteFrame | null;
};

export type MoneyDenominationConfig = {
    denomination: number;
    sprite: SpriteFrame | null;
};

export function planMoneyBreakdown(
    totalAmount: number,
    tiers: readonly MoneyDenominationConfig[],
): MoneyBreakdownPiece[] {
    const amount = Math.max(0, Math.floor(totalAmount));
    if (amount <= 0) {
        return [];
    }

    const sorted = [...tiers]
        .filter((tier) => tier && tier.denomination > 0)
        .sort((left, right) => right.denomination - left.denomination);

    if (sorted.length === 0) {
        return [{ amount, sprite: null }];
    }

    let remaining = amount;
    const pieces: MoneyBreakdownPiece[] = [];

    for (const tier of sorted) {
        const denomination = Math.max(1, Math.floor(tier.denomination));
        const count = Math.floor(remaining / denomination);
        if (count <= 0) {
            continue;
        }

        for (let index = 0; index < count; index += 1) {
            pieces.push({
                amount: denomination,
                sprite: tier.sprite ?? null,
            });
        }

        remaining -= count * denomination;
    }

    if (remaining > 0) {
        const fallbackTier = sorted[sorted.length - 1];
        pieces.push({
            amount: remaining,
            sprite: fallbackTier?.sprite ?? null,
        });
    }

    return pieces;
}

/** Ближайший номинал к сумме (при ничьей — тот, что ≤ суммы). */
export function pickNearestMoneyDenomination(
    amount: number,
    tiers: readonly MoneyDenominationConfig[],
): MoneyDenominationConfig | null {
    const value = Math.max(0, Math.floor(amount));
    const valid = tiers.filter((tier) => tier && tier.denomination > 0 && Number.isFinite(tier.denomination));
    if (valid.length === 0) {
        return null;
    }

    let best = valid[0];
    let bestDist = Math.abs(best.denomination - value);

    for (let index = 1; index < valid.length; index += 1) {
        const tier = valid[index];
        const dist = Math.abs(tier.denomination - value);
        if (dist < bestDist) {
            best = tier;
            bestDist = dist;
            continue;
        }

        if (dist === bestDist) {
            const bestOver = best.denomination > value;
            const tierOver = tier.denomination > value;
            if (bestOver && !tierOver) {
                best = tier;
            } else if (bestOver === tierOver && tier.denomination > best.denomination) {
                best = tier;
            }
        }
    }

    return best;
}
