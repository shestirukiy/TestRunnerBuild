import {
    Collider2D,
    Node,
    Sprite,
    Tween,
    UITransform,
    Vec3,
    tween,
} from 'cc';
import type { ItemRecord } from '../ItemDatabase';
import { PoliceChaser } from '../PoliceChaser';
import { InventoryStore } from './InventoryStore';
import type { InventoryChange, InventoryEntry, InventoryMove, InventorySaleChange } from './InventoryTypes';
import type { InventoryIconView } from './InventoryIconView';
import type { InventoryLayout } from './InventoryLayout';

const OVERFLOW_DROP_VISUAL_NAME = 'OverflowDropVisual';

import type { InventoryAnimatorSettings } from './InventoryAnimatorSettings';

export type InventoryAnimatorHost = {
    isValid: boolean;
    node: Node;
    getSettings(): InventoryAnimatorSettings;
    getContainerTransform(): UITransform | null;
    getIconContainer(): Node | null;
    getStableLayer(): Node | null;
    getSlotContentSize(): { width: number; height: number };
};

type PendingCollect = {
    itemNode: Node;
    item: ItemRecord;
    preferredSlotIndex: number | null;
    onOverflowComplete?: () => void;
    onReleased?: () => void;
};

export class InventoryAnimator {
    private readonly pending: PendingCollect[] = [];
    private processing = false;

    constructor(
        private readonly host: InventoryAnimatorHost,
        private readonly layout: InventoryLayout,
        private readonly iconView: InventoryIconView,
    ) {}

    public isBusy() {
        return this.processing || this.pending.length > 0;
    }

    public enqueueCollect(
        itemNode: Node,
        item: ItemRecord,
        preferredSlotIndex: number | null,
        onOverflowComplete?: () => void,
        onReleased?: () => void,
    ): boolean {
        if (!itemNode?.isValid) {
            return false;
        }

        this.prepareQueuedItem(itemNode);
        this.pending.push({
            itemNode,
            item,
            preferredSlotIndex,
            onOverflowComplete,
            onReleased,
        });
        this.layoutQueueVisuals();
        void this.processQueue();
        return true;
    }

    /** @deprecated Используй enqueueCollect */
    public collectItem(
        itemNode: Node,
        item: ItemRecord,
        preferredSlotIndex: number,
        onInventoryFull?: () => void,
    ): boolean {
        return this.enqueueCollect(itemNode, item, preferredSlotIndex, onInventoryFull);
    }

    /** @deprecated Используй enqueueCollect */
    public playOverflow(itemNode: Node, item: ItemRecord, onComplete?: () => void): boolean {
        return this.enqueueCollect(itemNode, item, null, onComplete);
    }

    public playSale(change: InventorySaleChange, targetWorldPosition: Vec3 | null, onComplete?: () => void) {
        if (change.removedEntryIds.length <= 0) {
            onComplete?.();
            return;
        }

        const duration = this.host.getSettings().saleFlyDuration;
        let pending = change.removedEntryIds.length;

        const finishAll = () => {
            onComplete?.();
        };

        const finishOne = () => {
            pending -= 1;
            if (pending > 0) {
                return;
            }

            finishAll();
        };

        for (const entryId of change.removedEntryIds) {
            const iconNode = this.iconView.detachIconForFlight(entryId);
            if (!iconNode?.isValid) {
                this.iconView.removeIcon(entryId);
                finishOne();
                continue;
            }

            this.reparentItemToStableLayer(iconNode);

            if (targetWorldPosition) {
                tween(iconNode)
                    .to(duration, { worldPosition: targetWorldPosition }, { easing: 'sineIn' })
                    .call(() => {
                        if (iconNode.isValid) {
                            iconNode.destroy();
                        }
                        finishOne();
                    })
                    .start();
            } else {
                iconNode.destroy();
                finishOne();
            }
        }
    }

    public playSaleLayoutShift(moves: readonly InventoryMove[], onComplete?: () => void) {
        void this.runSaleLayoutShift(moves).then(() => {
            onComplete?.();
        });
    }

    private async runSaleLayoutShift(moves: readonly InventoryMove[]) {
        const entries = InventoryStore.getAll();
        this.iconView.purgeOrphanIcons(entries);

        if (moves.length > 0) {
            await this.playLayoutShiftMoves(moves);
        }

        await this.iconView.syncInstantAsync(InventoryStore.getAll());
    }

    private async processQueue() {
        if (this.processing) {
            return;
        }

        this.processing = true;

        while (this.pending.length > 0) {
            const job = this.pending.shift()!;
            this.layoutQueueVisuals();

            if (!job.itemNode.isValid) {
                job.onReleased?.();
                continue;
            }

            try {
                await this.flyItemToCollectTarget(job.itemNode, job.preferredSlotIndex);
                if (!job.itemNode.isValid) {
                    continue;
                }

                if (job.preferredSlotIndex === null) {
                    await this.runOverflowSequence(job.itemNode, job.item);
                    job.onOverflowComplete?.();
                } else {
                    await this.runNormalCollectSequence(
                        job.itemNode,
                        job.item,
                        job.preferredSlotIndex,
                    );
                }
            } finally {
                job.onReleased?.();
            }
        }

        this.processing = false;
    }

    private async runNormalCollectSequence(itemNode: Node, item: ItemRecord, preferredSlotIndex: number) {
        if (!itemNode.isValid) {
            return;
        }

        const result = InventoryStore.collectItemWithChange({
            item,
            preferredSlotIndex,
        });
        if (!result) {
            return;
        }

        itemNode.destroy();
        await this.playShiftChange(result.change);
        await this.playGroupingIfNeeded(result.entry.id);
        PoliceChaser.notifyTheftCommitted();
    }

    private async runOverflowSequence(itemNode: Node, item: ItemRecord) {
        this.iconView.stopAllTweens();

        const entries = InventoryStore.getAll();
        if (!entries.length || !itemNode.isValid) {
            return;
        }

        const droppedEntry = entries[Math.floor(Math.random() * entries.length)];
        await this.playOverflowSqueeze(
            itemNode,
            item,
            droppedEntry.id,
            droppedEntry.slotIndex ?? 0,
        );
    }

    private async flyItemToCollectTarget(itemNode: Node, preferredSlotIndex: number | null) {
        const settings = this.host.getSettings();
        const target = this.getCollectTargetWorldPosition(preferredSlotIndex);
        const scaleSlotIndex = preferredSlotIndex ?? Math.max(0, this.layout.cellCount - 1);
        const targetScale = this.resolveScaleToMatchSlot(itemNode, scaleSlotIndex);

        await new Promise<void>((resolve) => {
            Tween.stopAllByTarget(itemNode);
            tween(itemNode)
                .parallel(
                    tween().to(settings.flyInDuration, { worldPosition: target }, { easing: 'sineOut' }),
                    tween().to(settings.flyInDuration, { scale: targetScale }, { easing: 'sineIn' }),
                    tween().to(settings.flyInDuration, {
                        angle: 360 * Math.max(0, settings.flyInSpinTurns),
                    }, { easing: 'linear' }),
                )
                .call(resolve)
                .start();
        });
    }

    private getCollectTargetWorldPosition(preferredSlotIndex: number | null) {
        if (preferredSlotIndex !== null) {
            return this.iconView.getSlotWorldPosition(preferredSlotIndex);
        }

        return this.layout.getOverflowApproachWorldPosition(this.host.getContainerTransform());
    }

    private getShiftDuration() {
        return Math.max(0.05, this.host.getSettings().shiftDuration);
    }

    private getGroupingArcDuration() {
        return Math.max(0.05, this.host.getSettings().groupingArcDuration);
    }

    private getGroupingArcHeight() {
        const settings = this.host.getSettings();
        if (settings.groupingArcHeight > 0) {
            return settings.groupingArcHeight;
        }

        return Math.max(32, Math.abs(this.layout.cellSpacing) * 0.75);
    }

    private getSqueezeOffset() {
        const settings = this.host.getSettings();
        if (settings.squeezeOffset > 0) {
            return settings.squeezeOffset;
        }

        return Math.max(10, Math.abs(this.layout.cellSpacing) * 0.2);
    }

    private async playLayoutShiftMoves(moves: readonly InventoryMove[]) {
        if (moves.length === 0) {
            return;
        }

        const shiftDuration = this.getShiftDuration();

        for (const move of moves) {
            this.iconView.snapIconToSlot(move.entryId, move.fromSlot);

            const entry = InventoryStore.getById(move.entryId);
            if (entry && !this.iconView.hasIcon(move.entryId)) {
                await this.iconView.ensureIcon({ ...entry, slotIndex: move.fromSlot });
            }
        }

        await Promise.all(moves.map((move) =>
            this.tweenEntryMove(move.entryId, move.fromSlot, move.toSlot, shiftDuration),
        ));
    }

    private async playShiftChange(
        change: InventoryChange,
        options?: {
            createdEntry?: InventoryEntry;
            flyingItemNode?: Node;
            landingSlotIndex?: number;
        },
    ) {
        for (const entryId of change.removedEntryIds) {
            this.iconView.removeIcon(entryId);
        }

        const shiftMoves = change.moves.filter((move) => move.kind !== 'groupArc');
        const shiftDuration = this.getShiftDuration();
        const tasks: Promise<void>[] = [
            this.playLayoutShiftMoves(shiftMoves),
        ];

        const landingSlotIndex = options?.landingSlotIndex ?? options?.createdEntry?.slotIndex;
        if (options?.flyingItemNode?.isValid && landingSlotIndex !== null && landingSlotIndex !== undefined) {
            tasks.push(this.tweenFlyingNodeToSlot(
                options.flyingItemNode,
                landingSlotIndex,
                shiftDuration,
            ));
        }

        await Promise.all(tasks);

        if (options?.flyingItemNode?.isValid) {
            Tween.stopAllByTarget(options.flyingItemNode);
            options.flyingItemNode.destroy();
        }

        for (const addedEntry of change.addedEntries) {
            await this.iconView.ensureIcon(addedEntry);
        }

        if (!options?.flyingItemNode) {
            await this.iconView.syncInstantAsync(InventoryStore.getAll());
        }
    }

    private async playGroupingIfNeeded(entryId: string) {
        const groupingChange = InventoryStore.applyGroupingForEntry(entryId);
        if (!groupingChange || groupingChange.moves.length === 0) {
            await this.iconView.syncInstantAsync(InventoryStore.getAll());
            return;
        }

        await this.playGroupingChange(groupingChange, entryId);
        await this.iconView.syncInstantAsync(InventoryStore.getAll());
    }

    private async playGroupingChange(change: InventoryChange, groupEntryId: string) {
        const shiftDuration = this.getShiftDuration();
        const arcDuration = this.getGroupingArcDuration();
        const pushMoves = change.moves.filter((move) => move.entryId !== groupEntryId);
        const arcMove = change.moves.find((move) => move.entryId === groupEntryId);

        for (const move of change.moves) {
            this.iconView.snapIconToSlot(move.entryId, move.fromSlot);
            const entry = InventoryStore.getById(move.entryId);
            if (entry && !this.iconView.hasIcon(move.entryId)) {
                await this.iconView.ensureIcon({ ...entry, slotIndex: move.fromSlot });
            }
        }

        const tasks: Promise<void>[] = pushMoves.map((move) =>
            this.tweenEntryMove(move.entryId, move.fromSlot, move.toSlot, shiftDuration),
        );

        if (arcMove) {
            tasks.push(this.tweenEntryArc(arcMove.entryId, arcMove.fromSlot, arcMove.toSlot, arcDuration));
        }

        await Promise.all(tasks);
    }

    private async playOverflowSqueeze(
        itemNode: Node,
        item: ItemRecord,
        droppedEntryId: string,
        droppedSlotIndex: number,
    ) {
        if (!itemNode.isValid) {
            return;
        }

        const settings = this.host.getSettings();
        const pressOffset = this.getSqueezeOffset();
        const pressDirection = this.layout.cellSpacing >= 0 ? -1 : 1;

        for (const entry of InventoryStore.getAll()) {
            const iconNode = this.iconView.getIconNode(entry.id);
            if (!iconNode?.isValid) continue;

            Tween.stopAllByTarget(iconNode);
            const localStart = iconNode.position.clone();
            tween(iconNode)
                .to(settings.squeezePressDuration, {
                    position: new Vec3(
                        localStart.x + pressOffset * pressDirection,
                        localStart.y,
                        localStart.z,
                    ),
                }, { easing: 'quadOut' })
                .to(settings.squeezeReleaseDuration, { position: localStart }, { easing: 'quadIn' })
                .start();
        }

        const itemStartPosition = itemNode.getWorldPosition(new Vec3());
        const pressedItemPosition = itemStartPosition.clone();
        pressedItemPosition.x += pressOffset * pressDirection;

        await new Promise<void>((resolve) => {
            tween(itemNode)
                .to(settings.squeezePressDuration, { worldPosition: pressedItemPosition }, { easing: 'quadOut' })
                .to(settings.squeezeReleaseDuration, { worldPosition: itemStartPosition }, { easing: 'quadIn' })
                .call(resolve)
                .start();
        });

        await this.playOverflowShift(itemNode, item, droppedEntryId, droppedSlotIndex);
    }

    private async playOverflowShift(
        itemNode: Node,
        item: ItemRecord,
        droppedEntryId: string,
        droppedSlotIndex: number,
    ) {
        if (!itemNode.isValid) {
            return;
        }

        this.spawnOverflowDropVisual(droppedEntryId, droppedSlotIndex);

        const change = InventoryStore.applyOverflow(droppedEntryId, item);
        if (!change) {
            itemNode.destroy();
            return;
        }

        try {
            const landingSlotIndex = change.addedEntry.slotIndex ?? Math.max(0, this.layout.cellCount - 1);

            await this.playShiftChange({
                ...change,
                removedEntryIds: change.removedEntryIds.filter((entryId) => entryId !== droppedEntryId),
                moves: change.moves.filter((move) => move.entryId !== change.addedEntry.id),
            }, {
                createdEntry: change.addedEntry,
                flyingItemNode: itemNode,
                landingSlotIndex,
            });

            await this.playGroupingIfNeeded(change.addedEntry.id);
        } finally {
            if (itemNode.isValid) {
                itemNode.destroy();
            }
            this.clearOverflowDropVisuals();
            await this.iconView.syncInstantAsync(InventoryStore.getAll());
        }
    }

    private tweenEntryMove(entryId: string, fromSlot: number, toSlot: number, duration: number) {
        return new Promise<void>((resolve) => {
            const iconNode = this.iconView.getIconNode(entryId);
            if (!iconNode?.isValid) {
                resolve();
                return;
            }

            const iconContainer = this.host.getIconContainer();
            if (!iconContainer) {
                resolve();
                return;
            }

            const startWorld = this.iconView.getSlotWorldPosition(fromSlot);
            const endWorld = this.iconView.getSlotWorldPosition(toSlot);
            const worldScale = iconNode.getWorldScale(new Vec3());

            iconNode.setParent(iconContainer);
            iconNode.setWorldPosition(startWorld);
            iconNode.setWorldScale(worldScale);

            this.iconView.setIconMoving(entryId, true);
            tween(iconNode)
                .to(duration, { worldPosition: endWorld }, { easing: 'sineOut' })
                .call(() => {
                    if (iconNode.isValid) {
                        iconNode.setParent(iconContainer);
                        this.iconView.snapIconToSlot(entryId, toSlot);
                        iconNode.angle = 0;
                    } else {
                        this.iconView.setIconMoving(entryId, false);
                    }
                    resolve();
                })
                .start();
        });
    }

    private tweenEntryArc(entryId: string, fromSlot: number, toSlot: number, duration: number) {
        return new Promise<void>((resolve) => {
            const iconNode = this.iconView.getIconNode(entryId);
            if (!iconNode?.isValid) {
                resolve();
                return;
            }

            const iconContainer = this.host.getIconContainer();
            if (!iconContainer) {
                resolve();
                return;
            }

            const startWorld = this.iconView.getSlotWorldPosition(fromSlot);
            const endWorld = this.iconView.getSlotWorldPosition(toSlot);
            const worldScale = iconNode.getWorldScale(new Vec3());
            const arcHeight = this.getGroupingArcHeight();

            iconNode.setParent(iconContainer);
            iconNode.setWorldPosition(startWorld);
            iconNode.setWorldScale(worldScale);

            this.iconView.setIconMoving(entryId, true);
            const progress = { value: 0 };
            tween(progress)
                .to(duration, { value: 1 }, {
                    easing: 'sineInOut',
                    onUpdate: () => {
                        if (!iconNode.isValid) return;

                        const t = progress.value;
                        const x = startWorld.x + (endWorld.x - startWorld.x) * t;
                        const y = startWorld.y + (endWorld.y - startWorld.y) * t - Math.sin(Math.PI * t) * arcHeight;
                        const z = startWorld.z + (endWorld.z - startWorld.z) * t;
                        iconNode.setWorldPosition(new Vec3(x, y, z));
                    },
                })
                .call(() => {
                    if (iconNode.isValid) {
                        iconNode.setParent(iconContainer);
                        this.iconView.snapIconToSlot(entryId, toSlot);
                        iconNode.angle = 0;
                    } else {
                        this.iconView.setIconMoving(entryId, false);
                    }
                    resolve();
                })
                .start();
        });
    }

    private tweenFlyingNodeToSlot(itemNode: Node, slotIndex: number, duration: number) {
        return new Promise<void>((resolve) => {
            if (!itemNode.isValid) {
                resolve();
                return;
            }

            Tween.stopAllByTarget(itemNode);
            tween(itemNode)
                .to(duration, { worldPosition: this.iconView.getSlotWorldPosition(slotIndex) }, { easing: 'sineOut' })
                .call(resolve)
                .start();
        });
    }

    private prepareQueuedItem(itemNode: Node) {
        this.reparentItemToStableLayer(itemNode);

        const collider = itemNode.getComponent(Collider2D);
        if (collider) {
            collider.enabled = false;
        }
    }

    private layoutQueueVisuals() {
        const settings = this.host.getSettings();

        for (let index = 0; index < this.pending.length; index++) {
            const job = this.pending[index];
            if (!job.itemNode.isValid) continue;

            Tween.stopAllByTarget(job.itemNode);
            tween(job.itemNode)
                .to(settings.queueLayoutDuration, {
                    worldPosition: this.getQueueWorldPosition(job, index),
                }, { easing: 'sineOut' })
                .start();
        }
    }

    private getQueueWorldPosition(job: PendingCollect, queueIndex: number) {
        const base = this.getCollectTargetWorldPosition(job.preferredSlotIndex);
        if (queueIndex <= 0) {
            return base.clone();
        }

        const spacing = this.layout.cellSpacing * this.host.getSettings().queueSpacingMultiplier;
        return new Vec3(
            base.x + queueIndex * spacing,
            base.y,
            base.z,
        );
    }

    private spawnOverflowDropVisual(droppedEntryId: string, droppedSlotIndex: number) {
        void droppedSlotIndex;

        const iconNode = this.iconView.getIconNode(droppedEntryId);
        const iconContainer = this.host.getIconContainer();
        const sprite = iconNode?.getComponent(Sprite);
        if (!iconNode?.isValid || !sprite?.spriteFrame || !iconContainer) {
            return;
        }

        const visual = new Node(OVERFLOW_DROP_VISUAL_NAME);
        visual.setParent(iconContainer);
        visual.setWorldPosition(iconNode.getWorldPosition(new Vec3()));
        visual.setWorldRotation(iconNode.getWorldRotation());
        visual.setWorldScale(iconNode.getWorldScale(new Vec3()));
        visual.layer = iconContainer.layer;

        const sourceTransform = iconNode.getComponent(UITransform);
        const transform = visual.addComponent(UITransform);
        if (sourceTransform) {
            transform.setContentSize(sourceTransform.contentSize.clone());
            transform.anchorPoint = sourceTransform.anchorPoint.clone();
        }

        const visualSprite = visual.addComponent(Sprite);
        visualSprite.spriteFrame = sprite.spriteFrame;
        visualSprite.trim = sprite.trim;
        visualSprite.sizeMode = sprite.sizeMode;
        visualSprite.type = sprite.type;
        visualSprite.color = sprite.color.clone();
        visualSprite.customMaterial = sprite.customMaterial;
        visualSprite.markForUpdateRenderData();

        this.iconView.removeIcon(droppedEntryId);

        const settings = this.host.getSettings();
        const startLocal = visual.position.clone();
        const dropTargetY = startLocal.y - settings.overflowDropDistance;

        tween(visual)
            .to(settings.overflowDropDuration, { position: new Vec3(startLocal.x, dropTargetY, startLocal.z), angle: -360 }, { easing: 'quadIn' })
            .call(() => {
                if (visual.isValid) {
                    visual.destroy();
                }
            })
            .start();
    }

    private clearOverflowDropVisuals() {
        const iconContainer = this.host.getIconContainer();
        if (!iconContainer) return;

        for (const child of iconContainer.children.slice()) {
            if (child.name !== OVERFLOW_DROP_VISUAL_NAME) {
                continue;
            }

            Tween.stopAllByTarget(child);
            child.destroy();
        }
    }

    private reparentItemToStableLayer(itemNode: Node) {
        const stableLayer = this.host.getStableLayer();
        if (!stableLayer || itemNode.parent === stableLayer) {
            return;
        }

        const worldPosition = itemNode.getWorldPosition(new Vec3());
        const worldRotation = itemNode.getWorldRotation();
        const worldScale = itemNode.getWorldScale(new Vec3());
        itemNode.setParent(stableLayer);
        itemNode.setWorldPosition(worldPosition);
        itemNode.setWorldRotation(worldRotation);
        itemNode.setWorldScale(worldScale);
    }

    private resolveScaleToMatchSlot(itemNode: Node, slotIndex: number) {
        void slotIndex;

        const itemTransform = itemNode.getComponent(UITransform);
        const slotSize = this.host.getSlotContentSize();
        if (!itemTransform || slotSize.height <= 0) {
            return new Vec3(0.1, 0.1, 0.1);
        }

        const itemWorldScale = itemNode.getWorldScale(new Vec3());
        const itemWorldHeight = itemTransform.contentSize.height * Math.abs(itemWorldScale.y);
        if (itemWorldHeight <= 0) {
            return new Vec3(0.1, 0.1, 0.1);
        }

        const scaleRatio = slotSize.height / itemWorldHeight;
        return new Vec3(
            itemNode.scale.x * scaleRatio,
            itemNode.scale.y * scaleRatio,
            itemNode.scale.z,
        );
    }
}
