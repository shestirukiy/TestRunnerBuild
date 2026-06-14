import { _decorator, Component, Node, Vec3, Prefab, instantiate, find, CCFloat, CCInteger, Sprite, SpriteFrame, assetManager, Collider2D, tween, UITransform, Material } from 'cc';
import { ItemDatabase } from './ItemDatabase';
import type { ItemRecord } from './ItemDatabase';
import { InventoryEntry, InventoryStore } from './InventoryStore';
import { IconOutlineCopies } from './IconOutlineCopies';
const { ccclass, property } = _decorator;
const DEFAULT_OUTLINE_MATERIAL_UUID = '108887be-5d99-4da4-bee8-7b8de1d1193d';

type InventoryCellState = {
    index: number;
    node: Node;
    basePosition: Vec3;
    sprite: Sprite | null;
    outline: IconOutlineCopies | null;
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

    @property({
        type: CCFloat,
        displayName: 'Reorder Move Duration',
        tooltip: 'Длительность перестановки предметов в инвентаре в секундах'
    })
    reorderMoveDuration = 0.22;

    @property({
        type: CCFloat,
        displayName: 'Overflow Drop Distance',
        tooltip: 'На сколько вниз вываливается случайный предмет при переполнении'
    })
    overflowDropDistance = 700;

    @property({
        type: Material,
        displayName: 'Inventory Outline Material',
        tooltip: 'Материал обводки иконок в инвентаре'
    })
    inventoryOutlineMaterial: Material | null = null;

    private spawnedCells: Node[] = [];
    private cellStates: InventoryCellState[] = [];
    private defaultOutlineMaterialLoading = false;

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
        this.ensureInventoryOutlineMaterial();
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
        const reservedSlots = new Set(
            this.cellStates
                .filter((state) => state.reserved && !state.occupied)
                .map((state) => state.index)
        );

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

        for (const slotIndex of reservedSlots) {
            if (!usedSlots.has(slotIndex) && this.cellStates[slotIndex]) {
                this.cellStates[slotIndex].reserved = true;
            }
        }
    }

    public collectItem(itemNode: Node, item: ItemRecord, onInventoryFull?: () => void): boolean {
        const slot = this.resolveSlotForItem();
        if (!slot) {
            return this.playOverflowEffect(itemNode, onInventoryFull);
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
                itemNode.destroy();
                this.syncFromStoreAnimated(entry, slot.index);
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
            const position = new Vec3(this.cellStartX + i * this.cellSpacing, this.cellStartY, 0);
            cell.setParent(container);
            cell.setPosition(position);
            this.spawnedCells.push(cell);

            const sprite = cell.getComponent(Sprite);
            const outline = this.ensureCellOutline(cell);
            this.cellStates.push({
                index: i,
                node: cell,
                basePosition: position.clone(),
                sprite,
                outline,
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

    private playOverflowEffect(itemNode: Node, onComplete?: () => void): boolean {
        if (!itemNode || !itemNode.isValid || !this.cellStates.length) {
            return false;
        }

        const occupiedSlots = this.cellStates.filter((state) => state.occupied);
        if (!occupiedSlots.length) {
            return false;
        }

        const collider = itemNode.getComponent(Collider2D);
        if (collider) {
            collider.enabled = false;
        }

        const lastSlot = this.cellStates[this.cellStates.length - 1];
        const overflowWorldPosition = lastSlot.node.getWorldPosition(new Vec3());
        overflowWorldPosition.x += this.cellSpacing;

        tween(itemNode)
            .parallel(
                tween().to(0.25, { worldPosition: overflowWorldPosition }, { easing: 'sineOut' }),
                tween().to(0.25, { scale: this.resolveScaleToMatchSlot(itemNode, lastSlot.node) }, { easing: 'sineIn' }),
                tween().to(0.25, { angle: 720 }, { easing: 'linear' }),
            )
            .call(() => this.playInventorySqueezeEffect(itemNode, onComplete))
            .start();

        return true;
    }

    private playInventorySqueezeEffect(itemNode: Node, onComplete?: () => void) {
        if (!itemNode.isValid) {
            onComplete?.();
            return;
        }

        const filledSlots = this.cellStates.filter((state) => state.occupied);
        if (!filledSlots.length) {
            itemNode.destroy();
            onComplete?.();
            return;
        }

        const droppedSlot = filledSlots[Math.floor(Math.random() * filledSlots.length)];
        const pressOffset = Math.max(10, Math.abs(this.cellSpacing) * 0.2);
        const pressDirection = this.cellSpacing >= 0 ? -1 : 1;

        for (const state of filledSlots) {
            if (!state.node.isValid) continue;

            tween(state.node)
                .to(0.1, {
                    position: new Vec3(
                        state.basePosition.x + pressOffset * pressDirection,
                        state.basePosition.y,
                        state.basePosition.z
                    )
                }, { easing: 'quadOut' })
                .to(0.08, { position: state.basePosition.clone() }, { easing: 'quadIn' })
                .start();
        }

        const itemStartPosition = itemNode.getWorldPosition(new Vec3());
        const pressedItemPosition = itemStartPosition.clone();
        pressedItemPosition.x += pressOffset * pressDirection;

        tween(itemNode)
            .to(0.1, { worldPosition: pressedItemPosition }, { easing: 'quadOut' })
            .to(0.08, { worldPosition: itemStartPosition }, { easing: 'quadIn' })
            .call(() => this.playInventoryDropAndShiftEffect(itemNode, droppedSlot, onComplete))
            .start();
    }

    private resolveScaleToMatchSlot(itemNode: Node, slotNode: Node) {
        const itemTransform = itemNode.getComponent(UITransform);
        const slotTransform = slotNode.getComponent(UITransform);
        if (!itemTransform || !slotTransform) {
            return new Vec3(0.1, 0.1, 0.1);
        }

        const itemWorldScale = itemNode.getWorldScale(new Vec3());
        const slotWorldScale = slotNode.getWorldScale(new Vec3());
        const itemWorldHeight = itemTransform.contentSize.height * Math.abs(itemWorldScale.y);
        const slotWorldHeight = slotTransform.contentSize.height * Math.abs(slotWorldScale.y);
        if (itemWorldHeight <= 0 || slotWorldHeight <= 0) {
            return new Vec3(0.1, 0.1, 0.1);
        }

        const scaleRatio = slotWorldHeight / itemWorldHeight;
        return new Vec3(
            itemNode.scale.x * scaleRatio,
            itemNode.scale.y * scaleRatio,
            itemNode.scale.z
        );
    }

    private playInventoryDropAndShiftEffect(itemNode: Node, droppedSlot: InventoryCellState, onComplete?: () => void) {
        if (!itemNode.isValid) {
            onComplete?.();
            return;
        }

        const dropTarget = new Vec3(
            droppedSlot.basePosition.x,
            droppedSlot.basePosition.y - this.overflowDropDistance,
            droppedSlot.basePosition.z
        );

        if (droppedSlot.node.isValid) {
            tween(droppedSlot.node)
                .to(0.45, { position: dropTarget, angle: droppedSlot.node.angle + 360 }, { easing: 'quadIn' })
                .start();
        }

        for (let i = droppedSlot.index + 1; i < this.cellStates.length; i++) {
            const state = this.cellStates[i];
            if (!state.occupied || !state.node.isValid) continue;

            tween(state.node)
                .to(0.25, { position: this.cellStates[i - 1].basePosition.clone() }, { easing: 'sineOut' })
                .start();
        }

        const newItemTargetWorldPosition = this.cellStates[this.cellStates.length - 1].node.getWorldPosition(new Vec3());
        tween(itemNode)
            .to(0.25, { worldPosition: newItemTargetWorldPosition }, { easing: 'sineOut' })
            .delay(0.2)
            .call(() => {
                onComplete?.();
            })
            .start();
    }

    private syncFromStoreAnimated(entry: InventoryEntry, landingSlotIndex: number) {
        const finalSlotIndex = entry.slotIndex;
        if (
            finalSlotIndex === null
            || finalSlotIndex >= landingSlotIndex
            || finalSlotIndex < 0
            || finalSlotIndex >= this.cellStates.length
            || landingSlotIndex < 0
            || landingSlotIndex >= this.cellStates.length
        ) {
            this.syncFromStorePreservingSprites();
            return;
        }

        const entriesBeforeMove = this.cellStates.map((state) => state.entry);
        const entriesAfterMove = this.resolveStoreEntriesBySlot();
        const shiftedEntries = entriesBeforeMove
            .map((slotEntry, fromIndex) => {
                if (!slotEntry) return null;

                const toIndex = entriesAfterMove.findIndex((nextEntry) => nextEntry?.id === slotEntry.id);
                return toIndex > fromIndex ? { fromIndex, toIndex } : null;
            })
            .filter((movement): movement is { fromIndex: number; toIndex: number } => movement !== null);

        this.resetCellPositions();
        this.applyEntryToSlot(this.cellStates[landingSlotIndex], entry);

        for (const movement of shiftedEntries) {
            const node = this.cellStates[movement.fromIndex].node;
            if (!node.isValid) continue;

            tween(node)
                .to(
                    this.reorderMoveDuration,
                    { position: this.cellStates[movement.toIndex].basePosition.clone() },
                    { easing: 'sineOut' }
                )
                .start();
        }

        this.tweenNodeThroughBottomArc(
            this.cellStates[landingSlotIndex].node,
            this.cellStates[landingSlotIndex].basePosition,
            this.cellStates[finalSlotIndex].basePosition,
            this.reorderMoveDuration,
            () => {
                this.syncFromStorePreservingSprites();
            }
        );
    }

    private syncFromStorePreservingSprites() {
        if (!this.cellStates.length) return;

        const cachedSpriteFrames = new Map<string, SpriteFrame | null>();
        const reservedSlots = new Set(
            this.cellStates
                .filter((state) => state.reserved && !state.occupied)
                .map((state) => state.index)
        );

        for (const state of this.cellStates) {
            if (state.entryId && state.sprite) {
                cachedSpriteFrames.set(state.entryId, state.sprite.spriteFrame);
            }

            if (state.node.isValid) {
                state.node.setPosition(state.basePosition);
                state.node.angle = 0;
            }

            state.occupied = false;
            state.reserved = false;
            state.entryId = null;
            state.entry = null;
            this.setSlotOutlineEnabled(state, false);
        }

        const entries = InventoryStore.getAll();
        const usedSlots = new Set<number>();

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
            this.applyEntryToSlot(this.cellStates[slotIndex], entry, cachedSpriteFrames.get(entry.id) ?? null);
        }

        for (let i = 0; i < this.cellStates.length; i++) {
            if (usedSlots.has(i)) continue;

            const state = this.cellStates[i];
            if (reservedSlots.has(i)) {
                state.reserved = true;
                continue;
            }

            if (state.sprite && state.baseSpriteFrame) {
                state.sprite.spriteFrame = state.baseSpriteFrame;
            }
        }
    }

    private resolveStoreEntriesBySlot(): Array<InventoryEntry | null> {
        const entriesBySlot: Array<InventoryEntry | null> = new Array(this.cellStates.length).fill(null);

        for (const entry of InventoryStore.getAll()) {
            const slotIndex = entry.slotIndex;
            if (slotIndex === null || slotIndex < 0 || slotIndex >= entriesBySlot.length || entriesBySlot[slotIndex]) {
                continue;
            }

            entriesBySlot[slotIndex] = entry;
        }

        return entriesBySlot;
    }

    private tweenNodeThroughBottomArc(node: Node, start: Vec3, end: Vec3, duration: number, onComplete: () => void) {
        if (!node.isValid) {
            onComplete();
            return;
        }

        const progress = { value: 0 };
        const arcHeight = Math.max(32, Math.abs(this.cellSpacing) * 0.75);

        tween(progress)
            .to(duration, { value: 1 }, {
                easing: 'sineInOut',
                onUpdate: () => {
                    if (!node.isValid) return;

                    const t = progress.value;
                    const x = start.x + (end.x - start.x) * t;
                    const y = start.y + (end.y - start.y) * t - Math.sin(Math.PI * t) * arcHeight;
                    const z = start.z + (end.z - start.z) * t;
                    node.setPosition(x, y, z);
                },
            })
            .call(onComplete)
            .start();
    }

    private resetCellPositions() {
        for (const state of this.cellStates) {
            if (state.node.isValid) {
                state.node.setPosition(state.basePosition);
            }
        }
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

    private applyEntryToSlot(slot: InventoryCellState, entry: InventoryEntry, cachedSpriteFrame: SpriteFrame | null = null) {
        slot.occupied = true;
        slot.reserved = false;
        slot.entryId = entry.id;
        slot.entry = entry;

        this.applyOutlineToSlot(slot, entry);

        if (!slot.sprite) return;

        const iconUuid = entry.iconUuid.trim();
        if (slot.baseSpriteFrame && !iconUuid) {
            slot.sprite.spriteFrame = slot.baseSpriteFrame;
            this.setSlotOutlineEnabled(slot, false);
            return;
        }

        if (cachedSpriteFrame) {
            slot.sprite.spriteFrame = cachedSpriteFrame;
            this.setSlotOutlineEnabled(slot, true);
        }

        void this.loadSpriteFrame(iconUuid).then((spriteFrame) => {
            if (!spriteFrame || !slot.node.isValid) return;
            if (slot.entryId !== entry.id) return;

            if (slot.sprite) {
                slot.sprite.spriteFrame = spriteFrame;
            }

            this.setSlotOutlineEnabled(slot, true);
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

        this.setSlotOutlineEnabled(slot, false);
    }

    private ensureCellOutline(cell: Node) {
        const outline = cell.getComponent(IconOutlineCopies) ?? cell.addComponent(IconOutlineCopies);
        outline.enabledOutline = false;

        if (this.inventoryOutlineMaterial) {
            outline.outlineMaterial = this.inventoryOutlineMaterial;
        }

        return outline;
    }

    private applyOutlineToSlot(slot: InventoryCellState, entry: InventoryEntry) {
        const outline = slot.outline ?? this.ensureCellOutline(slot.node);
        slot.outline = outline;
        this.ensureInventoryOutlineMaterial();
        outline.outlineMaterial = this.inventoryOutlineMaterial ?? outline.outlineMaterial;
        outline.outlineColor = ItemDatabase.getOutlineColorByValue(entry.value);
        this.setSlotOutlineEnabled(slot, false);
    }

    private setSlotOutlineEnabled(slot: InventoryCellState, enabled: boolean) {
        const outline = slot.outline;
        if (!outline) return;

        outline.enabledOutline = enabled;
        this.refreshSlotOutline(slot);
    }

    private refreshSlotOutline(slot: InventoryCellState) {
        const outline = slot.outline;
        if (!outline) return;

        outline.refreshOutline();
        this.scheduleOnce(() => outline.refreshOutline(), 0);
    }

    private ensureInventoryOutlineMaterial() {
        if (this.inventoryOutlineMaterial || this.defaultOutlineMaterialLoading) return;

        this.defaultOutlineMaterialLoading = true;
        assetManager.loadAny({ uuid: DEFAULT_OUTLINE_MATERIAL_UUID, type: Material }, (error, material) => {
            this.defaultOutlineMaterialLoading = false;
            if (error || !material || !this.isValid) return;

            this.inventoryOutlineMaterial = material;
            for (const state of this.cellStates) {
                if (!state.outline) continue;

                state.outline.outlineMaterial = material;
                if (state.occupied) {
                    this.refreshSlotOutline(state);
                }
            }
        });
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
