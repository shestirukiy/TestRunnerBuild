import { ItemRecord } from './ItemDatabase';

export type InventoryEntry = {
    id: string;
    displayName: string;
    category: string;
    value: string;
    price: number;
    iconPath: string;
    count: number;
};

const inventoryEntries = new Map<string, InventoryEntry>();

export class InventoryStore {
    public static addItem(item: ItemRecord, count = 1) {
        const current = inventoryEntries.get(item.id);
        if (current) {
            current.count += Math.max(1, Math.floor(count));
            return current;
        }

        const nextEntry: InventoryEntry = {
            id: item.id,
            displayName: item.displayName,
            category: item.category,
            value: item.value,
            price: item.price,
            iconPath: item.iconPath,
            count: Math.max(1, Math.floor(count)),
        };

        inventoryEntries.set(item.id, nextEntry);
        return nextEntry;
    }

    public static getAll(): InventoryEntry[] {
        return Array.from(inventoryEntries.values()).map((entry) => ({ ...entry }));
    }

    public static getById(id: string): InventoryEntry | null {
        const entry = inventoryEntries.get(id);
        return entry ? { ...entry } : null;
    }

    public static clear() {
        inventoryEntries.clear();
    }
}
