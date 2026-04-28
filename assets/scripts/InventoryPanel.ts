import { _decorator, Component, Node, Vec3, Prefab, instantiate, find, CCFloat, CCInteger, Sprite, SpriteFrame, assetManager, Collider2D, tween } from 'cc';
import { ItemRecord } from './ItemDatabase';
import { InventoryEntry, InventoryStore } from './InventoryStore';
const { ccclass, property } = _decorator;

type InventoryCellState = {
    index: number;
    node: Node;
    sprite: Sprite | null;
    baseSpriteFrame: SpriteFrame | null;
    occupied: boolean;
    reserved: boolean;
    entryId: string | null;
    entry: InventoryEntry | null;
};

@ccclass('InventoryPanel')
export class InventoryPanel extends Component {
    public static instance: InventoryPanel | null = null;

    public static getInstance(): InventoryPanel | null {
        if (InventoryPanel.instance && InventoryPanel.instance.isValid) {
            return InventoryPanel.instance;
        }

        const candidates = [
            find('Canvas/InventoryPanel'),
            find('Canvas/InventoryPanel/Cells'),
            find('InventoryPanel'),
            find('InventoryPanel/Cells'),
        ];

        for (const candidate of candidates) {
            const panel = candidate?.getComponent(InventoryPanel);
            if (panel && panel.isValid) {
                InventoryPanel.instance = panel;
                return panel;
            }
        }

        return null;
    }

    @property(Prefab)
    cellPrefab: Prefab | null = null;

    @property(Node)
    cellContainer: Node | null = null;

    @property({
        type: CCInteger,
        displayName: 'Cell Count',
        tooltip: 'Количество ячеек в инвентаре'
    })
    cellCount = 8;

    @property({
        type: CCFloat,
        displayName: 'Cell Spacing',
        tooltip: 'Расстояние между ячейками по X'
    })
    cellSpacing = 64;

    @property({
        type: CCFloat,
        displayName: 'Cell Start X',
        tooltip: 'Стартовое смещение ячеек по X'
    })
    cellStartX = 0;

    @property({
        type: CCFloat,
        displayName: 'Cell Start Y',
        tooltip: 'Стартовое смещение ячеек по Y'
    })
    cellStartY = 0;

    private spawnedCells: Node[] = [];
    private cellStates: InventoryCellState[] = [];

    onLoad() {
        if (InventoryPanel.instance && InventoryPanel.instance !== this) {
            this.destroy();
            return;
        }

        InventoryPanel.instance = this;
    }

    onDestroy() {
        if (InventoryPanel.instance === this) {
            InventoryPanel.instance = null;
        }
    }

    start() {
        this.buildCells();
        this.syncFromStore();
    }

    public initialize(count?: number) {
        if (count !== undefined) {
            this.cellCount = Math.max(0, Math.floor(count));
        }
        this.buildCells();
        this.syncFromStore();
    }

    public setCount(count: number) {
        this.cellCount = Math.max(0, Math.floor(count));
        this.buildCells();
        this.syncFromStore();
    }

    public clearCells() {
        for (const cell of this.spawnedCells) {
            if (cell && cell.isValid) {
                cell.destroy();
            }
        }
        this.spawnedCells.length = 0;
        this.cellStates.length = 0;
    }

    public syncFromStore() {
        if (!this.cellStates.length) return;

        const entries = InventoryStore.getAll();
        const usedSlots = new Set<number>();

        for (const state of this.cellStates) {
            this.resetCell(state);
        }

        for (const entry of entries) {
            let slotIndex = entry.slotIndex;

            if (slotIndex === null || slotIndex < 0 || slotIndex >= this.cellStates.length || usedSlots.has(slotIndex)) {
                slotIndex = this.findFirstFreeSlotIndex(usedSlots);
                if (slotIndex === null) {
                    continue;
                }

                InventoryStore.setSlotIndex(entry.id, slotIndex);
            }

            usedSlots.add(slotIndex);
            this.applyEntryToSlot(this.cellStates[slotIndex], entry);
        }
    }

    public collectItem(itemNode: Node, item: ItemRecord): boolean {
        const slot = this.resolveSlotForItem();
        if (!slot) {
            return false;
        }

        if (!itemNode || !itemNode.isValid) {
            return false;
        }

        const targetWorldPos = slot.node.getWorldPosition(new Vec3());
        const collider = itemNode.getComponent(Collider2D);
        if (collider) {
            collider.enabled = false;
        }

        slot.reserved = true;
        tween(itemNode)
            .parallel(
                tween().to(0.25, { worldPosition: targetWorldPos }, { easing: 'sineOut' }),
                tween().to(0.25, { scale: new Vec3(0.1, 0.1, 0.1) }, { easing: 'sineIn' }),
                tween().to(0.25, { angle: 720 }, { easing: 'linear' }),
            )
            .call(() => {
                if (!itemNode.isValid) return;

                const entry = InventoryStore.addItem(item, 1, slot.index);
                this.applyEntryToSlot(slot, entry);
                itemNode.destroy();
            })
            .start();

        return true;
    }

    private resolveCellContainer(): Node | null {
        return this.cellContainer
            || this.node.getChildByName('Cells')
            || find('Canvas/InventoryPanel/Cells')
            || find('Canvas/Cells')
            || find('InventoryPanel/Cells')
            || find('Cells');
    }

    private buildCells() {
        const container = this.resolveCellContainer();
        if (!container) return;

        this.clearCells();

        for (const child of container.children.slice()) {
            child.destroy();
        }

        if (!this.cellPrefab) return;

        const count = Math.max(0, Math.floor(this.cellCount));
        for (let i = 0; i < count; i++) {
            const cell = instantiate(this.cellPrefab);
            cell.setParent(container);
            cell.setPosition(new Vec3(this.cellStartX + i * this.cellSpacing, this.cellStartY, 0));
            this.spawnedCells.push(cell);

            const sprite = cell.getComponent(Sprite);
            this.cellStates.push({
                index: i,
                node: cell,
                sprite,
                baseSpriteFrame: sprite?.spriteFrame ?? null,
                occupied: false,
                reserved: false,
                entryId: null,
                entry: null,
            });
        }
    }

    private resolveSlotForItem(): InventoryCellState | null {
        return this.cellStates.find((state) => !state.occupied && !state.reserved) ?? null;
    }

    private findFirstFreeSlotIndex(usedSlots: Set<number>): number | null {
        for (let i = 0; i < this.cellStates.length; i++) {
            if (!usedSlots.has(i) && !this.cellStates[i].occupied && !this.cellStates[i].reserved) {
                return i;
            }
        }

        for (let i = 0; i < this.cellStates.length; i++) {
            if (!usedSlots.has(i)) {
                return i;
            }
        }

        return null;
    }

    private applyEntryToSlot(slot: InventoryCellState, entry: InventoryEntry) {
        slot.occupied = true;
        slot.reserved = false;
        slot.entryId = entry.id;
        slot.entry = entry;

        if (!slot.sprite) return;

        if (slot.baseSpriteFrame && !entry.iconUuid.trim()) {
            slot.sprite.spriteFrame = slot.baseSpriteFrame;
            return;
        }

        void this.loadSpriteFrame(entry.iconUuid).then((spriteFrame) => {
            if (!spriteFrame || !slot.node.isValid) return;
            if (slot.entryId !== entry.id) return;

            if (slot.sprite) {
                slot.sprite.spriteFrame = spriteFrame;
            }
        });
    }

    private resetCell(slot: InventoryCellState) {
        slot.occupied = false;
        slot.reserved = false;
        slot.entryId = null;
        slot.entry = null;

        if (slot.sprite && slot.baseSpriteFrame) {
            slot.sprite.spriteFrame = slot.baseSpriteFrame;
        }
    }

    private loadSpriteFrame(iconUuid: string): Promise<SpriteFrame | null> {
        const normalizedUuid = iconUuid.trim();
        if (!normalizedUuid) {
            return Promise.resolve(null);
        }

        return new Promise((resolve) => {
            assetManager.loadAny({ uuid: normalizedUuid, type: SpriteFrame }, (error, spriteFrame) => {
                if (error || !spriteFrame) {
                    resolve(null);
                    return;
                }

                resolve(spriteFrame);
            });
        });
    }
}
