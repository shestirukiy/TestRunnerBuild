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
