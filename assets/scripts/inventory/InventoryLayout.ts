import { UITransform, Vec3 } from 'cc';
import type { InventoryEntry } from './InventoryTypes';
import { buildSlotSnapshot, computeInventoryChange, type InventoryChange, type SlotSnapshot } from './InventoryTypes';

export type InventoryLayoutConfig = {
    cellStartX: number;
    cellStartY: number;
    cellSpacing: number;
    cellCount: number;
};

export class InventoryLayout {
    private readonly config: InventoryLayoutConfig;

    constructor(config: InventoryLayoutConfig) {
        this.config = { ...config };
    }

    public updateConfig(config: Partial<InventoryLayoutConfig>) {
        Object.assign(this.config, config);
    }

    public get cellCount() {
        return this.config.cellCount;
    }

    public get cellSpacing() {
        return this.config.cellSpacing;
    }

    public getSlotLocalPosition(slotIndex: number) {
        return new Vec3(
            this.config.cellStartX + slotIndex * this.config.cellSpacing,
            this.config.cellStartY,
            0,
        );
    }

    public localToWorld(localPosition: Vec3, containerTransform: UITransform | null) {
        if (!containerTransform) {
            return localPosition.clone();
        }

        return containerTransform.convertToWorldSpaceAR(localPosition, new Vec3());
    }

    public getSlotWorldPosition(slotIndex: number, containerTransform: UITransform | null) {
        return this.localToWorld(this.getSlotLocalPosition(slotIndex), containerTransform);
    }

    public getOverflowApproachLocalPosition() {
        const lastSlotIndex = Math.max(0, this.config.cellCount - 1);
        const position = this.getSlotLocalPosition(lastSlotIndex);
        position.x += this.config.cellSpacing;
        return position;
    }

    public getOverflowApproachWorldPosition(containerTransform: UITransform | null) {
        return this.localToWorld(this.getOverflowApproachLocalPosition(), containerTransform);
    }

    public findFirstFreeSlotIndex(
        entries: readonly InventoryEntry[],
        reservedSlots: ReadonlySet<number> = new Set(),
    ): number | null {
        const usedSlots = new Set<number>();

        for (const entry of entries) {
            if (entry.slotIndex !== null && entry.slotIndex >= 0) {
                usedSlots.add(entry.slotIndex);
            }
        }

        for (let slotIndex = 0; slotIndex < this.config.cellCount; slotIndex++) {
            if (!usedSlots.has(slotIndex) && !reservedSlots.has(slotIndex)) {
                return slotIndex;
            }
        }

        return null;
    }

    public isFull(entries: readonly InventoryEntry[], reservedSlots: ReadonlySet<number> = new Set()) {
        return this.findFirstFreeSlotIndex(entries, reservedSlots) === null;
    }

    public static computeChange(
        before: SlotSnapshot,
        afterEntries: readonly InventoryEntry[],
        removedEntryIds: string[],
        addedEntryIds: string[],
    ): InventoryChange {
        return computeInventoryChange(before, afterEntries, removedEntryIds, addedEntryIds);
    }

    public static snapshot(entries: readonly InventoryEntry[]) {
        return buildSlotSnapshot(entries);
    }
}
