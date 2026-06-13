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
        this.moveEntryAfterMatchingItem(nextEntry);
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
    }
}
