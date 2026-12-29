import {
    assetManager,
    Material,
    Node,
    Size,
    Sprite,
    SpriteFrame,
    Tween,
    UITransform,
    Vec3,
} from 'cc';
import { ItemDatabase } from '../ItemDatabase';
import { IconOutlineCopies } from '../IconOutlineCopies';
import type { InventoryCellDisplay, InventoryEntry } from './InventoryTypes';
import type { InventoryLayout } from './InventoryLayout';

const DEFAULT_OUTLINE_MATERIAL_UUID = '108887be-5d99-4da4-bee8-7b8de1d1193d';

type IconVisual = {
    entryId: string;
    node: Node;
    sprite: Sprite;
    outline: IconOutlineCopies;
    slotIndex: number;
    price: number;
    count: number;
    isMoving: boolean;
};

export type InventoryIconViewConfig = {
    iconContainer: Node;
    containerTransform: UITransform | null;
    layout: InventoryLayout;
    slotContentSize: Size;
    outlineMaterial: Material | null;
    onRequestOutlineMaterial?: () => Material | null;
    onInventoryChanged?: () => void;
};

export class InventoryIconView {
    private readonly icons = new Map<string, IconVisual>();
    private readonly ensureIconPromises = new Map<string, Promise<IconVisual | null>>();
    private syncTask: Promise<void> = Promise.resolve();
    private config: InventoryIconViewConfig;
    private defaultOutlineMaterialLoading = false;
    private cachedOutlineMaterial: Material | null = null;

    constructor(config: InventoryIconViewConfig) {
        this.config = config;
        this.cachedOutlineMaterial = config.outlineMaterial;
    }

    public updateConfig(config: Partial<InventoryIconViewConfig>) {
        Object.assign(this.config, config);
        if (config.outlineMaterial) {
            this.cachedOutlineMaterial = config.outlineMaterial;
        }
    }

    public hasIcon(entryId: string) {
        return this.icons.has(entryId);
    }

    public getIconNode(entryId: string) {
        return this.icons.get(entryId)?.node ?? null;
    }

    public getSlotIndex(entryId: string) {
        return this.icons.get(entryId)?.slotIndex ?? null;
    }

    public setIconMoving(entryId: string, isMoving: boolean) {
        const visual = this.icons.get(entryId);
        if (!visual) {
            return;
        }

        visual.isMoving = isMoving;
        this.notifyChanged();
    }

    public getRestingValueAtSlot(slotIndex: number): InventoryCellDisplay | null {
        for (const visual of this.icons.values()) {
            if (visual.isMoving || visual.slotIndex !== slotIndex) {
                continue;
            }

            return {
                price: visual.price,
                count: visual.count,
            };
        }

        return null;
    }

    public stopAllTweens() {
        for (const visual of this.icons.values()) {
            Tween.stopAllByTarget(visual.node);
            visual.node.angle = 0;
            visual.isMoving = false;
            if (visual.slotIndex >= 0) {
                this.placeIconAtSlot(visual, visual.slotIndex, false);
            }
        }

        this.notifyChanged();
    }

    public snapIconToSlot(entryId: string, slotIndex: number) {
        const visual = this.icons.get(entryId);
        if (!visual) return;

        visual.isMoving = false;
        this.placeIconAtSlot(visual, slotIndex, false);
        this.notifyChanged();
    }

    public purgeOrphanIcons(activeEntries: readonly InventoryEntry[]) {
        const activeIds = new Set(activeEntries.map((entry) => entry.id));

        for (const entryId of [...this.icons.keys()]) {
            if (!activeIds.has(entryId)) {
                this.removeIcon(entryId);
            }
        }

        this.reconcileUntrackedContainerChildren();
    }

    public resetTracking() {
        this.icons.clear();
        this.ensureIconPromises.clear();
    }

    public detachIconForFlight(entryId: string) {
        const visual = this.icons.get(entryId);
        if (!visual) {
            return null;
        }

        Tween.stopAllByTarget(visual.node);
        visual.isMoving = true;
        this.icons.delete(entryId);
        this.notifyChanged();
        return visual.node;
    }

    public syncInstant(entries: readonly InventoryEntry[]) {
        void this.syncInstantAsync(entries);
    }

    public async syncInstantAsync(entries: readonly InventoryEntry[]) {
        this.syncTask = this.syncTask
            .catch(() => undefined)
            .then(() => this.syncInstantInternal(entries));
        return this.syncTask;
    }

    private async syncInstantInternal(entries: readonly InventoryEntry[]) {
        const activeIds = new Set(entries.map((entry) => entry.id));

        for (const entryId of [...this.icons.keys()]) {
            if (!activeIds.has(entryId)) {
                this.removeIcon(entryId);
            }
        }

        for (const entry of entries) {
            if (entry.slotIndex === null || entry.slotIndex < 0) {
                continue;
            }

            await this.ensureIcon(entry);
        }

        this.reconcileSlotOccupancy(entries);
        this.reconcileUntrackedContainerChildren();
        this.notifyChanged();
    }

    private reconcileSlotOccupancy(entries: readonly InventoryEntry[]) {
        const entryById = new Map(entries.map((entry) => [entry.id, entry]));
        const occupiedSlots = new Map<number, string>();

        for (const [entryId, visual] of [...this.icons]) {
            const entry = entryById.get(entryId);
            if (!entry || entry.slotIndex === null || entry.slotIndex < 0) {
                this.removeIcon(entryId);
                continue;
            }

            if (visual.isMoving) {
                continue;
            }

            if (visual.slotIndex !== entry.slotIndex) {
                this.placeIconAtSlot(visual, entry.slotIndex, false);
            }

            const existingOwner = occupiedSlots.get(visual.slotIndex);
            if (existingOwner && existingOwner !== entryId) {
                this.removeIcon(entryId);
                continue;
            }

            occupiedSlots.set(visual.slotIndex, entryId);
        }
    }

    private reconcileUntrackedContainerChildren() {
        const iconContainer = this.config.iconContainer;
        if (!iconContainer?.isValid) {
            return;
        }

        const trackedNodeIds = new Set<string>();

        for (const visual of this.icons.values()) {
            if (visual.node?.isValid) {
                trackedNodeIds.add(visual.node.uuid);
            }
        }

        for (const child of iconContainer.children.slice()) {
            if (trackedNodeIds.has(child.uuid)) {
                continue;
            }

            if (InventoryIconView.isStrayInventoryVisual(child)) {
                Tween.stopAllByTarget(child);
                child.destroy();
            }
        }
    }

    /** Удаляет незатреканные иконки/обводки в контейнере и на stable-layer (клоны бонус-продажи). */
    public purgeStrayVisuals(extraRoots: readonly (Node | null | undefined)[] = []) {
        this.reconcileUntrackedContainerChildren();

        for (const root of extraRoots) {
            if (!root?.isValid) {
                continue;
            }

            for (const child of root.children.slice()) {
                if (!InventoryIconView.isStrayInventoryVisual(child)) {
                    continue;
                }

                // Не трогаем живые иконки, которые всё ещё в map.
                if (this.isTrackedNode(child)) {
                    continue;
                }

                Tween.stopAllByTarget(child);
                child.destroy();
            }
        }
    }

    public static isStrayInventoryVisual(node: Node) {
        const name = node.name;
        // IconOutlineCopies_* — живые сиблинги обводки, ими владеет IconOutlineCopies.
        // Их нельзя чистить здесь: sync после сбора сносит обводку на несколько кадров.
        return name.startsWith('Icon_')
            || name.includes('_BonusClone')
            || name === 'OverflowDropVisual';
    }

    private isTrackedNode(node: Node) {
        for (const visual of this.icons.values()) {
            if (visual.node === node) {
                return true;
            }
        }

        return false;
    }

    public async ensureIcon(entry: InventoryEntry, cachedSpriteFrame: SpriteFrame | null = null) {
        const pending = this.ensureIconPromises.get(entry.id);
        if (pending) {
            return pending;
        }

        const task = this.ensureIconInternal(entry, cachedSpriteFrame).finally(() => {
            this.ensureIconPromises.delete(entry.id);
        });
        this.ensureIconPromises.set(entry.id, task);
        return task;
    }

    private async ensureIconInternal(entry: InventoryEntry, cachedSpriteFrame: SpriteFrame | null = null) {
        if (entry.slotIndex === null || entry.slotIndex < 0) {
            return null;
        }

        let visual = this.icons.get(entry.id);
        if (!visual) {
            visual = this.createIconVisual(entry.id);
            this.icons.set(entry.id, visual);
        }

        visual.slotIndex = entry.slotIndex;
        visual.price = entry.price;
        visual.count = entry.count;
        visual.isMoving = false;
        await this.applySprite(visual, entry, cachedSpriteFrame);
        this.applyOutline(visual, entry);
        this.placeIconAtSlot(visual, entry.slotIndex, false);
        this.notifyChanged();
        return visual;
    }

    public removeIcon(entryId: string) {
        const visual = this.icons.get(entryId);
        if (!visual) return;

        Tween.stopAllByTarget(visual.node);
        visual.outline?.disposeOutlineRoot();
        visual.node.destroy();
        this.icons.delete(entryId);
        this.notifyChanged();
    }

    public placeIconAtSlot(visual: IconVisual, slotIndex: number, useWorldSpace: boolean) {
        visual.slotIndex = slotIndex;

        if (useWorldSpace) {
            visual.node.setWorldPosition(this.getSlotWorldPosition(slotIndex));
            return;
        }

        visual.node.setPosition(this.config.layout.getSlotLocalPosition(slotIndex));
    }

    public getSlotWorldPosition(slotIndex: number) {
        return this.config.layout.getSlotWorldPosition(slotIndex, this.config.containerTransform);
    }

    public getSlotLocalPosition(slotIndex: number) {
        return this.config.layout.getSlotLocalPosition(slotIndex);
    }

    public captureSpriteFrame(entryId: string) {
        return this.icons.get(entryId)?.sprite.spriteFrame ?? null;
    }

    private createIconVisual(entryId: string): IconVisual {
        const iconNode = new Node(`Icon_${entryId}`);
        iconNode.setParent(this.config.iconContainer);
        iconNode.setPosition(Vec3.ZERO);

        const transform = iconNode.addComponent(UITransform);
        transform.setContentSize(this.config.slotContentSize.clone());
        transform.anchorPoint.set(0.5, 0.5);

        const sprite = iconNode.addComponent(Sprite);
        const outline = iconNode.addComponent(IconOutlineCopies);
        outline.enabledOutline = false;
        outline.outlineMaterial = this.cachedOutlineMaterial ?? this.config.outlineMaterial;

        return {
            entryId,
            node: iconNode,
            sprite,
            outline,
            slotIndex: -1,
            price: 0,
            count: 1,
            isMoving: false,
        };
    }

    private notifyChanged() {
        this.config.onInventoryChanged?.();
    }

    private async applySprite(
        visual: IconVisual,
        entry: InventoryEntry,
        cachedSpriteFrame: SpriteFrame | null,
    ) {
        const iconUuid = entry.iconUuid.trim();
        if (!iconUuid) {
            visual.node.active = false;
            visual.sprite.spriteFrame = null;
            return;
        }

        const spriteFrame = cachedSpriteFrame ?? await this.loadSpriteFrame(iconUuid);
        if (!spriteFrame || !visual.node.isValid) {
            return;
        }

        visual.node.active = true;
        visual.sprite.trim = false;
        visual.sprite.type = Sprite.Type.SIMPLE;
        visual.sprite.sizeMode = Sprite.SizeMode.RAW;
        visual.sprite.spriteFrame = spriteFrame;

        const rawSize = spriteFrame.originalSize;
        const fitScale = Math.min(
            this.config.slotContentSize.width / Math.max(rawSize.width, 1),
            this.config.slotContentSize.height / Math.max(rawSize.height, 1),
        );
        visual.node.setScale(fitScale, fitScale, 1);
        visual.sprite.markForUpdateRenderData();
        this.refreshOutline(visual);
    }

    private applyOutline(visual: IconVisual, entry: InventoryEntry) {
        this.ensureOutlineMaterial();
        visual.outline.outlineMaterial = this.cachedOutlineMaterial ?? visual.outline.outlineMaterial;
        visual.outline.outlineColor = ItemDatabase.getOutlineColorByValue(entry.value);
        visual.outline.enabledOutline = visual.node.active;
        this.refreshOutline(visual);
    }

    private refreshOutline(visual: IconVisual) {
        visual.outline.refreshOutline();
    }

    private ensureOutlineMaterial() {
        if (this.cachedOutlineMaterial || this.defaultOutlineMaterialLoading) {
            return;
        }

        const provided = this.config.onRequestOutlineMaterial?.();
        if (provided) {
            this.cachedOutlineMaterial = provided;
            return;
        }

        this.defaultOutlineMaterialLoading = true;
        assetManager.loadAny({ uuid: DEFAULT_OUTLINE_MATERIAL_UUID, type: Material }, (error, material) => {
            this.defaultOutlineMaterialLoading = false;
            if (error || !material) {
                return;
            }

            this.cachedOutlineMaterial = material;
            for (const visual of this.icons.values()) {
                visual.outline.outlineMaterial = material;
                this.refreshOutline(visual);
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
