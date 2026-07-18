import type { ItemCategory, ItemRecord } from '../ItemDatabase';
import { ItemDatabase } from '../ItemDatabase';
import {
    buildSlotSnapshot,
    cloneEntry,
    computeInventoryChange,
} from './InventoryTypes';
import type {
    CategorySalePlan,
    CollectItemInput,
    InventoryChange,
    InventoryEntry,
    InventorySaleChange,
    InventorySaleResult,
    OverflowChange,
    SlotSnapshot,
} from './InventoryTypes';
import { SaleRules } from './SaleRules';

const inventoryEntries: InventoryEntry[] = [];
let nextInventoryEntryId = 1;

export class InventoryStore {
    public static addItem(
        item: ItemRecord,
        count = 1,
        slotIndex: number | null = null,
        options?: { skipGrouping?: boolean },
    ) {
        return InventoryStore.insertEntry(item, count, slotIndex, options).entry;
    }

    public static addItemWithChange(
        item: ItemRecord,
        slotIndex: number | null = null,
        count = 1,
        options?: { skipGrouping?: boolean },
    ): { entry: InventoryEntry; change: InventoryChange } {
        const before = InventoryStore.snapshotSlots();
        const { entry } = InventoryStore.insertEntry(item, count, slotIndex, {
            skipGrouping: options?.skipGrouping ?? true,
        });
        const afterEntries = InventoryStore.getRawEntries();

        return {
            entry: cloneEntry(entry),
            change: computeInventoryChange(before, afterEntries, [], [entry.id]),
        };
    }

    public static applyGroupingForEntry(entryId: string): InventoryChange | null {
        const entry = inventoryEntries.find((candidate) => candidate.id === entryId);
        if (!entry) {
            return null;
        }

        const before = InventoryStore.snapshotSlots();
        const slotBefore = entry.slotIndex;
        InventoryStore.moveEntryAfterMatchingItem(entry);
        InventoryStore.compactSlots();

        if (slotBefore === null || entry.slotIndex === null || slotBefore === entry.slotIndex) {
            return null;
        }

        const afterEntries = InventoryStore.getRawEntries();
        const change = computeInventoryChange(before, afterEntries, [], []);
        change.moves = change.moves.map((move) => ({
            ...move,
            kind: move.entryId === entryId ? 'groupArc' : 'shift',
        }));

        return change;
    }

    public static collectItemWithChange(input: CollectItemInput): { entry: InventoryEntry; change: InventoryChange } | null {
        return InventoryStore.addItemWithChange(input.item, input.preferredSlotIndex ?? null, 1);
    }

    public static applyOverflow(droppedEntryId: string, item: ItemRecord): OverflowChange | null {
        const before = InventoryStore.snapshotSlots();
        const droppedEntry = inventoryEntries.find((entry) => entry.id === droppedEntryId);
        if (!droppedEntry) {
            return null;
        }

        const droppedCopy = cloneEntry(droppedEntry);
        const droppedIndex = inventoryEntries.findIndex((entry) => entry.id === droppedEntryId);
        inventoryEntries.splice(droppedIndex, 1);
        InventoryStore.compactSlots();

        const { entry: addedEntry } = InventoryStore.insertEntry(item, 1, inventoryEntries.length, {
            skipGrouping: true,
        });
        const afterEntries = InventoryStore.getRawEntries();
        const change = computeInventoryChange(before, afterEntries, [droppedEntryId], [addedEntry.id]);

        return {
            ...change,
            droppedEntryId,
            droppedEntry: droppedCopy,
            addedEntry: cloneEntry(addedEntry),
        };
    }

    public static planCategorySale(category: ItemCategory): CategorySalePlan {
        const soldEntries = inventoryEntries
            .filter((entry) => InventoryStore.resolveEntryCategory(entry) === category)
            .map((entry) => cloneEntry({
                ...entry,
                category: InventoryStore.resolveEntryCategory(entry),
            }));

        const overlayGroups = SaleRules.planOverlayGroups(soldEntries);
        const overlayEntryIds = new Set(overlayGroups.flatMap((group) => group.entryIds));
        const regularEntries = soldEntries.filter((entry) => !overlayEntryIds.has(entry.id));
        const regularEntryIds = regularEntries.map((entry) => entry.id);
        const regularPrice = SaleRules.calcRegularSalePrice(regularEntries);
        const overlayBasePrice = overlayGroups.reduce((sum, group) => sum + group.groupBase, 0);
        const bonusPrice = overlayGroups.reduce((sum, group) => sum + group.bonusAmount, 0);
        const basePrice = regularPrice + overlayBasePrice;

        return {
            category,
            soldEntries,
            overlayGroups,
            regularEntryIds,
            basePrice,
            bonusPrice,
        };
    }

    public static sellByCategory(category: ItemCategory): InventorySaleChange {
        return InventoryStore.sellByCategoryWithChange(category).change;
    }

    public static sellByCategoryWithChange(category: ItemCategory): InventorySaleResult {
        const plan = InventoryStore.planCategorySale(category);
        if (plan.soldEntries.length === 0) {
            return {
                change: {
                    category,
                    soldEntries: [],
                    removedEntryIds: [],
                    bonuses: [],
                    basePrice: 0,
                    bonusPrice: 0,
                    totalPrice: 0,
                    totalCount: 0,
                    layoutMoves: [],
                },
            };
        }

        const before = InventoryStore.snapshotSlots();
        const removedEntryIds = plan.soldEntries.map((entry) => entry.id);

        for (const soldEntry of plan.soldEntries) {
            const index = inventoryEntries.findIndex((entry) => entry.id === soldEntry.id);
            if (index >= 0) {
                inventoryEntries.splice(index, 1);
            }
        }

        InventoryStore.compactSlots();
        const afterEntries = InventoryStore.getRawEntries();
        const layoutMoves = computeInventoryChange(before, afterEntries, [], []).moves;

        return {
            change: {
                category,
                soldEntries: plan.soldEntries,
                removedEntryIds,
                bonuses: [],
                basePrice: plan.basePrice,
                bonusPrice: plan.bonusPrice,
                totalPrice: plan.basePrice + plan.bonusPrice,
                totalCount: plan.soldEntries.reduce((sum, entry) => sum + entry.count, 0),
                layoutMoves,
            },
        };
    }

    public static setSlotIndex(id: string, slotIndex: number | null) {
        const entry = inventoryEntries.find((entry) => entry.id === id);
        if (!entry) return null;

        entry.slotIndex = slotIndex !== null ? Math.max(0, Math.floor(slotIndex)) : null;
        return cloneEntry(entry);
    }

    public static getAll(): InventoryEntry[] {
        return inventoryEntries.map((entry) => cloneEntry(entry));
    }

    public static getById(id: string): InventoryEntry | null {
        const entry = inventoryEntries.find((entry) => entry.id === id);
        return entry ? cloneEntry(entry) : null;
    }

    public static snapshotSlots(): SlotSnapshot {
        return buildSlotSnapshot(inventoryEntries);
    }

    public static clear() {
        inventoryEntries.length = 0;
        nextInventoryEntryId = 1;
    }

    /** @deprecated Используй applyOverflow — store меняется сразу и возвращает change. */
    public static overflowReplaceAtSlot(droppedEntryId: string, item: ItemRecord) {
        return InventoryStore.applyOverflow(droppedEntryId, item)?.addedEntry ?? null;
    }

    private static resolveEntryCategory(entry: InventoryEntry): ItemCategory {
        return ItemDatabase.getById(entry.itemId)?.category ?? entry.category;
    }

    private static getRawEntries() {
        return inventoryEntries;
    }

    private static insertEntry(
        item: ItemRecord,
        count = 1,
        slotIndex: number | null = null,
        options?: { skipGrouping?: boolean },
    ) {
        const nextEntry: InventoryEntry = {
            id: `${item.id}#${nextInventoryEntryId++}`,
            itemId: item.id,
            displayName: item.displayName,
            category: item.category,
            value: item.value,
            price: item.price,
            iconUuid: item.iconUuid,
            count: Math.max(1, Math.floor(count)),
            slotIndex: slotIndex !== null ? Math.max(0, Math.floor(slotIndex)) : null,
        };

        inventoryEntries.push(nextEntry);
        if (!options?.skipGrouping) {
            InventoryStore.moveEntryAfterMatchingItem(nextEntry);
        }
        InventoryStore.compactSlots();

        return { entry: nextEntry };
    }

    private static compactSlots() {
        inventoryEntries
            .sort((left, right) => {
                const leftSlotIndex = left.slotIndex ?? Number.MAX_SAFE_INTEGER;
                const rightSlotIndex = right.slotIndex ?? Number.MAX_SAFE_INTEGER;
                return leftSlotIndex - rightSlotIndex;
            })
            .forEach((entry, index) => {
                entry.slotIndex = index;
            });
    }

    private static moveEntryAfterMatchingItem(entry: InventoryEntry) {
        if (entry.slotIndex === null || entry.slotIndex <= 0) return;

        const entriesBySlot = inventoryEntries
            .filter((entry) => entry.slotIndex !== null)
            .sort((left, right) => {
                const leftSlotIndex = left.slotIndex ?? 0;
                const rightSlotIndex = right.slotIndex ?? 0;
                return leftSlotIndex - rightSlotIndex;
            });

        const currentIndex = entriesBySlot.findIndex((slotEntry) => slotEntry.id === entry.id);
        if (currentIndex <= 0) return;

        let targetIndex: number | null = null;
        for (let i = currentIndex - 1; i >= 0; i--) {
            if (entriesBySlot[i].itemId === entry.itemId) {
                targetIndex = i + 1;
                break;
            }
        }

        if (targetIndex === null || targetIndex >= currentIndex) return;

        const [movedEntry] = entriesBySlot.splice(currentIndex, 1);
        entriesBySlot.splice(targetIndex, 0, movedEntry);

        for (let i = 0; i < entriesBySlot.length; i++) {
            entriesBySlot[i].slotIndex = i;
        }

        InventoryStore.compactSlots();
    }
}

export type { InventoryEntry, InventoryChange, OverflowChange, InventorySaleChange, InventorySaleResult } from './InventoryTypes';
