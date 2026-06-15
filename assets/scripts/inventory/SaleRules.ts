import type { InventoryEntry } from './InventoryTypes';
import type { SaleBonus, SaleBonusKind } from './InventoryTypes';

const BONUS_MULTIPLIER: Record<SaleBonusKind, number> = {
    pair: 0.25,
    triple: 0.5,
};

export class SaleRules {
    public static evaluateBonuses(entries: readonly InventoryEntry[]): SaleBonus[] {
        const sortedEntries = [...entries].sort((left, right) => {
            const leftSlot = left.slotIndex ?? Number.MAX_SAFE_INTEGER;
            const rightSlot = right.slotIndex ?? Number.MAX_SAFE_INTEGER;
            return leftSlot - rightSlot;
        });

        const bonuses: SaleBonus[] = [];
        let runStart = 0;

        while (runStart < sortedEntries.length) {
            const itemId = sortedEntries[runStart].itemId;
            let runEnd = runStart + 1;

            while (runEnd < sortedEntries.length && sortedEntries[runEnd].itemId === itemId) {
                runEnd += 1;
            }

            const runLength = runEnd - runStart;
            const runEntries = sortedEntries.slice(runStart, runEnd);
            const runBasePrice = runEntries.reduce((sum, entry) => sum + entry.price * entry.count, 0);

            if (runLength >= 3) {
                bonuses.push({
                    kind: 'triple',
                    itemId,
                    entryIds: runEntries.slice(0, 3).map((entry) => entry.id),
                    bonusAmount: Math.floor(runBasePrice * BONUS_MULTIPLIER.triple),
                });
            } else if (runLength >= 2) {
                bonuses.push({
                    kind: 'pair',
                    itemId,
                    entryIds: runEntries.slice(0, 2).map((entry) => entry.id),
                    bonusAmount: Math.floor(runBasePrice * BONUS_MULTIPLIER.pair),
                });
            }

            runStart = runEnd;
        }

        return bonuses;
    }

    public static calculatePrices(entries: readonly InventoryEntry[], bonuses: readonly SaleBonus[]) {
        const basePrice = entries.reduce((sum, entry) => sum + entry.price * entry.count, 0);
        const bonusPrice = bonuses.reduce((sum, bonus) => sum + bonus.bonusAmount, 0);

        return {
            basePrice,
            bonusPrice,
            totalPrice: basePrice + bonusPrice,
        };
    }
}
