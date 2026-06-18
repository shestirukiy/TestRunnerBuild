import {
    _decorator,
    CCFloat,
    CCInteger,
    Component,
    find,
    instantiate,
    Material,
    Node,
    Prefab,
    Size,
    UITransform,
    Vec3,
} from 'cc';
import type { ItemRecord } from '../ItemDatabase';
import { InventoryAnimator, type InventoryAnimatorHost } from './InventoryAnimator';
import { InventoryAnimatorSettings } from './InventoryAnimatorSettings';
import { InventoryIconView } from './InventoryIconView';
import { InventoryLayout } from './InventoryLayout';
import { InventoryStore } from './InventoryStore';
import type { InventorySaleChange } from './InventoryTypes';

const { ccclass, property } = _decorator;

type InventoryCellState = {
    index: number;
    node: Node;
    basePosition: Vec3;
    baseScale: Vec3;
    baseContentSize: Size;
};

@ccclass('InventoryPanel')
export class InventoryPanel extends Component implements InventoryAnimatorHost {
    public static instance: InventoryPanel | null = null;

    public static getInstance(): InventoryPanel | null {
        if (InventoryPanel.instance && InventoryPanel.instance.isValid) {
            return InventoryPanel.instance;
        }

        const candidates = [
            find('Canvas/Inventory'),
            find('Canvas/InventoryPanel'),
            find('Inventory'),
            find('InventoryPanel'),
        ];

        for (const candidate of candidates) {
            const panel = candidate?.getComponent(InventoryPanel);
            if (panel && panel.isValid) {
                InventoryPanel.instance = panel;
                return panel;
            }
        }

        const nestedCandidates = [
            find('Canvas/InventoryPanel/Cells'),
            find('Canvas/Cells'),
            find('InventoryPanel/Cells'),
        ];

        for (const candidate of nestedCandidates) {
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

    @property({ type: CCInteger, displayName: 'Cell Count' })
    cellCount = 8;

    @property({ type: CCFloat, displayName: 'Cell Spacing' })
    cellSpacing = 64;

    @property({ type: CCFloat, displayName: 'Cell Start X' })
    cellStartX = 0;

    @property({ type: CCFloat, displayName: 'Cell Start Y' })
    cellStartY = 0;

    @property({
        type: InventoryAnimatorSettings,
        displayName: 'Animator Settings',
        tooltip: 'Настройки анимаций сбора, переполнения, группировки и очереди',
    })
    animatorSettings = new InventoryAnimatorSettings();

    @property({ type: Material, displayName: 'Inventory Outline Material' })
    inventoryOutlineMaterial: Material | null = null;

    private spawnedCells: Node[] = [];
    private cellStates: InventoryCellState[] = [];
    private iconContainer: Node | null = null;
    private reservedSlots = new Set<number>();
    private layout: InventoryLayout | null = null;
    private iconView: InventoryIconView | null = null;
    private animator: InventoryAnimator | null = null;

    onLoad() {
        if (InventoryPanel.instance && InventoryPanel.instance !== this) {
            this.destroy();
            return;
        }

        InventoryPanel.instance = this;
        this.rebuildView();
    }

    onDestroy() {
        if (InventoryPanel.instance === this) {
            InventoryPanel.instance = null;
        }
    }

    start() {
        if (!this.animator) {
            this.rebuildView();
        }
    }

    public initialize(count?: number) {
        if (count !== undefined) {
            this.cellCount = Math.max(0, Math.floor(count));
        }
        this.rebuildView();
    }

    public setCount(count: number) {
        this.cellCount = Math.max(0, Math.floor(count));
        this.rebuildView();
    }

    public syncFromStore() {
        this.iconView?.syncInstant(InventoryStore.getAll());
    }

    public collectItem(itemNode: Node, item: ItemRecord, onInventoryFull?: () => void): boolean {
        if (!this.animator) {
            return false;
        }

        const preferredSlotIndex = this.resolvePreferredSlotIndex();
        if (preferredSlotIndex !== null) {
            this.reservedSlots.add(preferredSlotIndex);
        }

        const started = this.animator.enqueueCollect(
            itemNode,
            item,
            preferredSlotIndex,
            onInventoryFull,
            () => {
                if (preferredSlotIndex !== null) {
                    this.reservedSlots.delete(preferredSlotIndex);
                }
            },
        );

        if (!started && preferredSlotIndex !== null) {
            this.reservedSlots.delete(preferredSlotIndex);
        }

        return started;
    }

    public playSale(change: InventorySaleChange, targetWorldPosition: Vec3 | null, onComplete?: () => void) {
        this.animator?.playSale(change, targetWorldPosition, onComplete);
    }

    public getIconNode(entryId: string) {
        return this.iconView?.getIconNode(entryId) ?? null;
    }

    public removeIconByEntryId(entryId: string) {
        this.iconView?.removeIcon(entryId);
    }

    public getSettings() {
        return this.animatorSettings;
    }

    public getContainerTransform() {
        return this.resolveCellContainer()?.getComponent(UITransform) ?? null;
    }

    public getIconContainer() {
        return this.iconContainer;
    }

    public getStableLayer() {
        return this.resolveCellContainer()?.parent ?? this.node.parent ?? find('Canvas');
    }

    public getSlotContentSize() {
        const sample = this.cellStates[0];
        return {
            width: sample?.baseContentSize.width ?? 60,
            height: sample?.baseContentSize.height ?? 60,
        };
    }

    private rebuildView() {
        this.buildCells();
        this.ensureServices();
        this.syncFromStore();
    }

    private ensureServices() {
        const container = this.resolveCellContainer();
        if (!container) {
            return;
        }

        this.layout = new InventoryLayout({
            cellStartX: this.cellStartX,
            cellStartY: this.cellStartY,
            cellSpacing: this.cellSpacing,
            cellCount: this.cellStates.length,
        });

        this.iconContainer = this.ensureIconContainer(container);
        const containerTransform = container.getComponent(UITransform);
        const slotContentSize = this.cellStates[0]?.baseContentSize ?? new Size(60, 60);

        this.iconView = new InventoryIconView({
            iconContainer: this.iconContainer,
            containerTransform,
            layout: this.layout,
            slotContentSize,
            outlineMaterial: this.inventoryOutlineMaterial,
            onRequestOutlineMaterial: () => this.inventoryOutlineMaterial,
        });

        this.animator = new InventoryAnimator(this, this.layout, this.iconView);
    }

    private resolvePreferredSlotIndex(): number | null {
        if (!this.layout || !this.cellStates.length) {
            const index = this.cellStates.findIndex((state) => !this.reservedSlots.has(state.index));
            return index >= 0 ? index : null;
        }

        return this.layout.findFirstFreeSlotIndex(InventoryStore.getAll(), this.reservedSlots);
    }

    private resolveCellContainer(): Node | null {
        return this.cellContainer
            || this.node.getChildByName('Cells')
            || find('Canvas/InventoryPanel/Cells')
            || find('Canvas/Cells')
            || find('InventoryPanel/Cells')
            || find('Cells');
    }

    private ensureIconContainer(container: Node) {
        let icons = container.getChildByName('Icons');
        if (!icons) {
            icons = new Node('Icons');
            icons.setParent(container);
            icons.setPosition(Vec3.ZERO);
        }

        return icons;
    }

    private buildCells() {
        const container = this.resolveCellContainer();
        if (!container) return;

        this.clearCells();

        const icons = container.getChildByName('Icons');
        if (icons) {
            for (const child of icons.children.slice()) {
                child.destroy();
            }
        }

        for (const child of container.children.slice()) {
            if (child.name === 'Icons') {
                continue;
            }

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

            const transform = cell.getComponent(UITransform);
            this.cellStates.push({
                index: i,
                node: cell,
                basePosition: position.clone(),
                baseScale: cell.scale.clone(),
                baseContentSize: transform?.contentSize.clone() ?? new Size(60, 60),
            });
        }
    }

    private clearCells() {
        for (const cell of this.spawnedCells) {
            if (cell && cell.isValid) {
                cell.destroy();
            }
        }

        this.spawnedCells.length = 0;
        this.cellStates.length = 0;
    }
}

export { InventoryStore } from './InventoryStore';
export type {
    InventoryEntry,
    InventoryChange,
    OverflowChange,
    InventorySaleChange,
} from './InventoryTypes';
