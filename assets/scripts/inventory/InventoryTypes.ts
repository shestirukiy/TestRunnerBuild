import type { ItemCategory, ItemRecord, ItemValue } from '../ItemDatabase';

export type InventoryCellDisplay = {
    price: number;
    count: number;
};

export type InventoryEntry = {
    id: string;
    itemId: string;
    displayName: string;
    category: ItemCategory;
    value: ItemValue;
    price: number;
    iconUuid: string;
    count: number;
    slotIndex: number | null;
};

export type InventoryMoveKind = 'shift' | 'groupArc';

export type InventoryMove = {
    entryId: string;
    fromSlot: number;
    toSlot: number;
    kind?: InventoryMoveKind;
};

export type InventoryChange = {
    removedEntryIds: string[];
    addedEntries: InventoryEntry[];
    moves: InventoryMove[];
};

export type OverflowChange = InventoryChange & {
    droppedEntryId: string;
    droppedEntry: InventoryEntry;
    addedEntry: InventoryEntry;
};

export type SaleBonusKind = 'pair' | 'triple';

export type SaleBonus = {
    kind: SaleBonusKind;
    itemId: string;
    entryIds: string[];
    bonusAmount: number;
};

export type OverlaySellGroup = {
    itemId: string;
    entries: InventoryEntry[];
    entryIds: string[];
    groupSize: number;
    groupBase: number;
    bonusAmount: number;
};

export type CategorySalePlan = {
    category: ItemCategory;
    soldEntries: InventoryEntry[];
    overlayGroups: OverlaySellGroup[];
    regularEntryIds: string[];
    basePrice: number;
    bonusPrice: number;
};

export type InventorySaleChange = {
    category: ItemCategory;
    soldEntries: InventoryEntry[];
    removedEntryIds: string[];
    bonuses: SaleBonus[];
    basePrice: number;
    bonusPrice: number;
    totalPrice: number;
    totalCount: number;
    layoutMoves: InventoryMove[];
};

export type InventorySaleResult = {
    change: InventorySaleChange;
};

export type SlotSnapshot = Map<string, number>;

export function cloneEntry(entry: InventoryEntry): InventoryEntry {
    return { ...entry };
}

export function buildSlotSnapshot(entries: readonly InventoryEntry[]): SlotSnapshot {
    const snapshot: SlotSnapshot = new Map();

    for (const entry of entries) {
        if (entry.slotIndex === null || entry.slotIndex < 0) {
            continue;
        }

        snapshot.set(entry.id, entry.slotIndex);
    }

    return snapshot;
}

export function computeInventoryChange(
    before: SlotSnapshot,
    afterEntries: readonly InventoryEntry[],
    removedEntryIds: string[],
    addedEntryIds: string[],
): InventoryChange {
    const addedSet = new Set(addedEntryIds);
    const moves: InventoryMove[] = [];

    for (const entry of afterEntries) {
        if (addedSet.has(entry.id)) {
            continue;
        }

        const fromSlot = before.get(entry.id);
        const toSlot = entry.slotIndex;
        if (fromSlot === undefined || toSlot === null || fromSlot === toSlot) {
            continue;
        }

        moves.push({
            entryId: entry.id,
            fromSlot,
            toSlot,
        });
    }

    return {
        removedEntryIds: [...removedEntryIds],
        addedEntries: afterEntries
            .filter((entry) => addedSet.has(entry.id))
            .map((entry) => cloneEntry(entry)),
        moves,
    };
}

export type CollectItemInput = {
    item: ItemRecord;
    preferredSlotIndex?: number | null;
};

export type OverflowInput = {
    droppedEntryId: string;
    item: ItemRecord;
};
