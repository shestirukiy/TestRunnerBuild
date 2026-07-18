import type { InventoryEntry } from './InventoryTypes';
import type { OverlaySellGroup } from './InventoryTypes';
import { LootProgression } from '../LootProgression';

export class SaleRules {
    public static calcBasePrice(entries: readonly InventoryEntry[]) {
        return entries.reduce((sum, entry) => sum + entry.price * entry.count, 0);
    }

    public static calcRegularSalePrice(entries: readonly InventoryEntry[]) {
        const multiplier = LootProgression.getSingleSellMultiplier();
        return Math.floor(SaleRules.calcBasePrice(entries) * multiplier);
    }

    public static calcOverlayBonus(groupBase: number, groupSize: number) {
        void groupSize;
        const multiplier = LootProgression.getTripleBonusMultiplier();
        return Math.floor(groupBase * multiplier);
    }

    public static planOverlayGroups(entries: readonly InventoryEntry[]): OverlaySellGroup[] {
        const buckets = new Map<string, InventoryEntry[]>();

        for (const entry of entries) {
            const bucket = buckets.get(entry.itemId) ?? [];
            bucket.push(entry);
            buckets.set(entry.itemId, bucket);
        }

        const groups: OverlaySellGroup[] = [];

        for (const [itemId, bucket] of buckets) {
            const groupSize = bucket.reduce((sum, entry) => sum + entry.count, 0);
            if (groupSize < 3) {
                continue;
            }

            const runEntries = [...bucket].sort((left, right) => {
                const leftSlot = left.slotIndex ?? Number.MAX_SAFE_INTEGER;
                const rightSlot = right.slotIndex ?? Number.MAX_SAFE_INTEGER;
                return leftSlot - rightSlot;
            });
            const groupBase = SaleRules.calcBasePrice(runEntries);

            groups.push({
                itemId,
                entries: runEntries.map((entry) => ({ ...entry })),
                entryIds: runEntries.map((entry) => entry.id),
                groupSize,
                groupBase,
                bonusAmount: SaleRules.calcOverlayBonus(groupBase, groupSize),
            });
        }

        groups.sort((left, right) => {
            const leftSlot = left.entries[0]?.slotIndex ?? Number.MAX_SAFE_INTEGER;
            const rightSlot = right.entries[0]?.slotIndex ?? Number.MAX_SAFE_INTEGER;
            return leftSlot - rightSlot;
        });

        return groups;
    }
}
