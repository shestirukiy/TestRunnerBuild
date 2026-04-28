import { ItemRecord } from './ItemDatabase';

export type InventoryEntry = {
    id: string;
    itemId: string;
    displayName: string;
    category: string;
    value: string;
    price: number;
    iconUuid: string;
    count: number;
    slotIndex: number | null;
};

const inventoryEntries: InventoryEntry[] = [];
let nextInventoryEntryId = 1;

export class InventoryStore {
    public static addItem(item: ItemRecord, count = 1, slotIndex: number | null = null) {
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
        return nextEntry;
    }

    public static setSlotIndex(id: string, slotIndex: number | null) {
        const entry = inventoryEntries.find((entry) => entry.id === id);
        if (!entry) return null;

        entry.slotIndex = slotIndex !== null ? Math.max(0, Math.floor(slotIndex)) : null;
        return entry;
    }

    public static getAll(): InventoryEntry[] {
        return inventoryEntries.map((entry) => ({ ...entry }));
    }

    public static getById(id: string): InventoryEntry | null {
        const entry = inventoryEntries.find((entry) => entry.id === id);
        return entry ? { ...entry } : null;
    }

    public static clear() {
        inventoryEntries.length = 0;
        nextInventoryEntryId = 1;
    }
}
