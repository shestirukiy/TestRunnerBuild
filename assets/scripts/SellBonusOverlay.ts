import {
    _decorator,
    Animation,
    assetManager,
    CCFloat,
    Component,
    input,
    Input,
    Label,
    Node,
    EventTouch,
    EventMouse,
    instantiate,
    Sprite,
    SpriteFrame,
    tween,
    UITransform,
    Vec3,
    Tween,
} from 'cc';
import { Coin } from './Coin';
import { GameTime } from './GameTime';
import type { Huckster } from './Huckster';
import { InventoryPanel } from './inventory/InventoryPanel';
import { InventoryStore } from './inventory/InventoryStore';
import type { InventorySaleChange, OverlaySellGroup } from './inventory/InventoryTypes';
import type { ItemCategory } from './ItemDatabase';
import { ScoreManager } from './ScoreManager';

const { ccclass, property } = _decorator;

const ICON_FLY_DURATION = 0.35;

@ccclass('SellBonusOverlay')
export class SellBonusOverlay extends Component {
    public static isActive = false;

    @property(Label)
    multiplierLabel: Label | null = null;

    @property(Label)
    bonusAmountLabel: Label | null = null;

    @property(Node)
    bonusItemContainer: Node | null = null;

    @property(Node)
    tapBlocker: Node | null = null;

    @property(Animation)
    rootAnimation: Animation | null = null;

    @property({
        type: CCFloat,
        displayName: 'Bonus Slot Spacing',
        tooltip: 'Расстояние между иконками в BonusItemContainer, если слоты не заданы вручную',
    })
    bonusSlotSpacing = 254;

    @property({
        type: CCFloat,
        displayName: 'Bonus Slot Y',
        tooltip: 'Локальная Y-позиция иконок в BonusItemContainer',
    })
    bonusSlotLocalY = 39;

    @property({
        type: CCFloat,
        displayName: 'Bonus Icon Arrival Scale',
        tooltip: 'Во сколько раз увеличить иконку при полёте на бонус-экран (1 = как в инвентаре)',
    })
    bonusIconArrivalScale = 1;

    @property({
        type: CCFloat,
        displayName: 'Display Duration',
    })
    displayDuration = 2;

    @property({
        type: CCFloat,
        displayName: 'Slow Mo Scale',
        tooltip: 'Скорость игры во время бонус-экрана (0.2 = 20% от обычной)',
    })
    slowMoScale = 0.2;

    @property({
        type: CCFloat,
        displayName: 'Slow Mo Ease In',
        tooltip: 'Сколько секунд (реального времени) занимает плавный вход в слоумо',
    })
    slowMoEaseIn = 0.35;

    @property({
        type: CCFloat,
        displayName: 'Slow Mo Ease Out',
        tooltip: 'Сколько секунд (реального времени) занимает плавный выход из слоумо',
    })
    slowMoEaseOut = 0.35;

    @property({
        type: CCFloat,
        displayName: 'Bonus Icon Fly To Huckster Duration',
        tooltip: 'Сколько секунд (реального времени) иконки летят к скупщику после бонус-экрана',
    })
    bonusIconFlyToHucksterDuration = 0.4;

    @property({
        type: CCFloat,
        displayName: 'Bonus Payout Delay',
        tooltip: 'Задержка в секундах (реального времени) после прилёта иконок к скупщику, перед выдачей бонусных монет',
    })
    bonusPayoutDelay = 0;

    private waitResolve: (() => void) | null = null;
    private runtimeBonusSlots: Node[] = [];
    private timeScaleFrameId = 0;

    onLoad() {
        this.node.active = false;
        this.resolveReferences();
    }

    onEnable() {
        input.on(Input.EventType.TOUCH_START, this.onTapSkip, this);
        input.on(Input.EventType.MOUSE_DOWN, this.onTapSkip, this);
    }

    onDisable() {
        input.off(Input.EventType.TOUCH_START, this.onTapSkip, this);
        input.off(Input.EventType.MOUSE_DOWN, this.onTapSkip, this);
        this.cancelTimeScaleTween();
        GameTime.reset();
    }

    public async runSale(huckster: Huckster, category: ItemCategory) {
        const plan = InventoryStore.planCategorySale(category);
        if (plan.soldEntries.length === 0) {
            return;
        }

        const panel = InventoryPanel.getInstance();
        const overlayCloneSets = await Promise.all(plan.overlayGroups.map(async (group) => ({
            group,
            icons: await this.createFlyingIcons(panel, group),
        })));

        const saleResult = InventoryStore.sellByCategoryWithChange(category);
        const change = saleResult.change;
        const sourceNode = huckster.getPayoutSourceNode();
        const overlayEntryIds = new Set(plan.overlayGroups.flatMap((group) => group.entryIds));

        SellBonusOverlay.isActive = true;

        try {
            if (change.basePrice > 0) {
                ScoreManager.instance?.playSalePayoutFrom(
                    sourceNode,
                    change.basePrice,
                    huckster.getMoneyCoinPrefab(),
                    huckster.getPayoutFlyDuration(),
                );
            }

            const regularChange = this.buildPartialSaleChange(change, plan.regularEntryIds);
            if (regularChange.removedEntryIds.length > 0) {
                await this.playSaleAsync(panel, regularChange, this.getHucksterWorldPosition(huckster));
            }

            for (const { group, icons } of overlayCloneSets) {
                await this.playOverlayGroup(group, icons, huckster, panel);
            }

            for (const entryId of overlayEntryIds) {
                panel?.removeIconByEntryId(entryId);
            }

            panel?.syncFromStore();

            if (change.basePrice > 0) {
                huckster.spawnPercentBonusCoins(change.basePrice, sourceNode);
            }
        } catch (error) {
            console.error('[SellBonusOverlay] Sale sequence failed:', error);
            this.hideOverlay();
            this.cancelTimeScaleTween();
            GameTime.reset();
        } finally {
            this.cancelTimeScaleTween();
            GameTime.reset();
            SellBonusOverlay.isActive = false;
        }
    }

    private async playOverlayGroup(
        group: OverlaySellGroup,
        flyingIcons: readonly Node[],
        huckster: Huckster,
        panel: InventoryPanel | null,
    ) {
        this.prepareOverlayRoot();
        const slots = this.resolveBonusSlotTargets(flyingIcons.length);
        this.hideBonusSlotVisuals(slots);
        await this.flyIconsToSlots(flyingIcons, slots);
        this.attachIconsToSlots(flyingIcons, slots);

        await this.easeTimeScaleUnscaled(this.slowMoScale, this.slowMoEaseIn);
        await this.showOverlay(group);
        await this.easeTimeScaleUnscaled(1, this.slowMoEaseOut);

        this.detachIconsForFlight(flyingIcons, panel?.getStableLayer() ?? null);
        this.hideOverlay();

        await this.flyIconsToHuckster(flyingIcons, huckster);
        this.destroyIcons(flyingIcons);

        for (const entryId of group.entryIds) {
            panel?.removeIconByEntryId(entryId);
        }

        if (this.bonusPayoutDelay > 0) {
            await this.wait(this.bonusPayoutDelay);
        }

        this.grantOverlayReward(huckster, group);
    }

    private grantOverlayReward(huckster: Huckster, group: OverlaySellGroup) {
        huckster.spawnCollectibleBonusCoins(group.bonusAmount, huckster.getPayoutSourceNode());
    }

    private prepareOverlayRoot() {
        this.resolveReferences();
        this.node.setPosition(0, 0, 0);
        this.node.active = true;
    }

    private resolveBonusSlotTargets(requiredCount: number) {
        const container = this.resolveBonusItemContainer();
        if (!container || requiredCount <= 0) {
            return [];
        }

        const manualSlots = container.children.filter((child) => child.isValid && !this.isRuntimeBonusSlot(child));
        if (manualSlots.length >= requiredCount) {
            return manualSlots.slice(0, requiredCount);
        }

        return this.ensureRuntimeBonusSlots(container, requiredCount, manualSlots);
    }

    private isRuntimeBonusSlot(node: Node) {
        return node.name.startsWith('RuntimeBonusSlot_');
    }

    private ensureRuntimeBonusSlots(
        container: Node,
        requiredCount: number,
        manualSlots: readonly Node[],
    ) {
        const positions = this.buildSlotLocalPositions(requiredCount);
        const slots: Node[] = [...manualSlots];

        for (let index = manualSlots.length; index < requiredCount; index += 1) {
            const existing = container.getChildByName(`RuntimeBonusSlot_${index}`);
            const anchor = existing ?? new Node(`RuntimeBonusSlot_${index}`);
            if (!existing) {
                anchor.setParent(container);
                anchor.layer = container.layer;
                this.runtimeBonusSlots.push(anchor);
            }
            slots.push(anchor);
        }

        for (let index = 0; index < requiredCount; index += 1) {
            const slot = slots[index];
            if (!slot?.isValid) {
                continue;
            }

            slot.setPosition(positions[index]);
        }

        return slots.slice(0, requiredCount);
    }

    private buildSlotLocalPositions(count: number) {
        if (count <= 0) {
            return [];
        }

        const centerOffset = (count - 1) * 0.5;
        return Array.from({ length: count }, (_, index) => new Vec3(
            (index - centerOffset) * this.bonusSlotSpacing,
            this.bonusSlotLocalY,
            0,
        ));
    }

    private clearRuntimeBonusSlots() {
        for (const slot of this.runtimeBonusSlots) {
            if (slot?.isValid) {
                slot.destroy();
            }
        }

        this.runtimeBonusSlots.length = 0;
    }

    private hideBonusSlotVisuals(slots: readonly Node[]) {
        for (const slot of slots) {
            if (!slot?.isValid) {
                continue;
            }

            for (const sprite of slot.getComponentsInChildren(Sprite)) {
                sprite.enabled = false;
            }

            for (const coin of slot.getComponentsInChildren(Coin)) {
                coin.enabled = false;
            }
        }
    }

    private attachIconsToSlots(icons: readonly Node[], slots: readonly Node[]) {
        for (let index = 0; index < icons.length; index += 1) {
            const icon = icons[index];
            const slot = slots[index] ?? slots[slots.length - 1];
            if (!icon?.isValid || !slot?.isValid) {
                continue;
            }

            const worldScale = icon.worldScale.clone();
            icon.setParent(slot);
            icon.layer = slot.layer;
            icon.setPosition(Vec3.ZERO);
            icon.setWorldScale(worldScale);
        }
    }

    private detachIconsForFlight(icons: readonly Node[], parent: Node | null) {
        if (!parent?.isValid) {
            return;
        }

        for (const icon of icons) {
            if (!icon?.isValid) {
                continue;
            }

            const worldPosition = icon.getWorldPosition();
            const worldScale = icon.worldScale.clone();
            icon.setParent(parent);
            icon.setWorldPosition(worldPosition);
            icon.setWorldScale(worldScale);
        }
    }

    private async showOverlay(group: OverlaySellGroup) {
        this.resolveReferences();

        if (this.multiplierLabel) {
            this.multiplierLabel.string = `X${group.groupSize} BONUS`;
        }

        if (this.bonusAmountLabel) {
            this.bonusAmountLabel.string = `${group.bonusAmount}₽`;
        }

        if (this.rootAnimation) {
            this.rootAnimation.stop();
            this.rootAnimation.play();
        }

        await new Promise<void>((resolve) => {
            this.waitResolve = resolve;
            setTimeout(() => this.finishWait(), this.displayDuration * 1000);
        });
    }

    private hideOverlay() {
        this.waitResolve = null;
        this.node.active = false;
        this.clearRuntimeBonusSlots();
    }

    private onTapSkip(event: EventTouch | EventMouse) {
        if (!this.node.activeInHierarchy) {
            return;
        }

        void event;
        this.finishWait();
    }

    private finishWait() {
        if (!this.waitResolve) {
            return;
        }

        const resolve = this.waitResolve;
        this.waitResolve = null;
        resolve();
    }

    private resolveReferences() {
        if (!this.multiplierLabel) {
            const startNode = this.node.getChildByName('Start');
            this.multiplierLabel = startNode?.getComponent(Label) ?? null;
        }

        if (!this.bonusAmountLabel) {
            const amountNode = this.node.getChildByName('BonusAmount');
            this.bonusAmountLabel = amountNode?.getComponent(Label) ?? null;
        }

        if (!this.bonusItemContainer) {
            this.bonusItemContainer = this.node.getChildByName('BonusItemContainer');
        }

        if (!this.tapBlocker) {
            this.tapBlocker = this.node.getChildByName('TapBlocker') ?? this.node;
        }

        if (!this.rootAnimation) {
            this.rootAnimation = this.node.getComponent(Animation)
                ?? this.node.getChildByName('Start')?.getComponent(Animation)
                ?? null;
        }
    }

    private resolveBonusItemContainer() {
        this.resolveReferences();
        return this.bonusItemContainer;
    }

    private async createFlyingIcons(panel: InventoryPanel | null, group: OverlaySellGroup) {
        const icons: Node[] = [];
        const parent = panel?.getStableLayer() ?? this.resolveBonusItemContainer();
        if (!parent) {
            return icons;
        }

        for (const entry of group.entries) {
            let source = panel?.getIconNode(entry.id);
            let fallbackSource = false;

            if (!source?.isValid) {
                source = await this.createFallbackIconNode(entry, parent);
                fallbackSource = true;
            }

            if (!source?.isValid) {
                continue;
            }

            const copies = Math.max(1, entry.count);
            for (let index = 0; index < copies; index += 1) {
                icons.push(this.cloneIconNode(source, parent));
            }

            if (fallbackSource) {
                source.destroy();
            }
        }

        return icons;
    }

    private createFallbackIconNode(entry: OverlaySellGroup['entries'][number], parent: Node) {
        const iconUuid = entry.iconUuid.trim();
        if (!iconUuid) {
            return Promise.resolve<Node | null>(null);
        }

        return new Promise<Node | null>((resolve) => {
            assetManager.loadAny({ uuid: iconUuid, type: SpriteFrame }, (error, spriteFrame) => {
                if (error || !spriteFrame) {
                    resolve(null);
                    return;
                }

                const iconNode = new Node(`Icon_${entry.id}_Fallback`);
                iconNode.setParent(parent);

                const transform = iconNode.addComponent(UITransform);
                transform.setContentSize(60, 60);

                const sprite = iconNode.addComponent(Sprite);
                sprite.spriteFrame = spriteFrame;
                sprite.sizeMode = Sprite.SizeMode.RAW;

                resolve(iconNode);
            });
        });
    }

    private cloneIconNode(source: Node, parent: Node) {
        const clone = instantiate(source);
        clone.name = `${source.name}_BonusClone`;
        clone.setParent(parent);
        clone.layer = source.layer;
        clone.setWorldPosition(source.getWorldPosition());
        clone.setWorldScale(source.worldScale);
        clone.angle = source.angle;
        return clone;
    }

    private async flyIconsToSlots(icons: readonly Node[], slots: readonly Node[]) {
        if (icons.length === 0) {
            return;
        }

        const scaleFactor = Math.max(0.01, this.bonusIconArrivalScale);

        await Promise.all(icons.map((icon, index) => {
            const slot = slots[index] ?? slots[slots.length - 1];
            if (!slot?.isValid) {
                return this.wait(ICON_FLY_DURATION);
            }

            const targetPos = slot.getWorldPosition(new Vec3());
            const targetScale = icon.scale.clone().multiplyScalar(scaleFactor);

            return new Promise<void>((resolve) => {
                Tween.stopAllByTarget(icon);
                tween(icon)
                    .parallel(
                        tween().to(ICON_FLY_DURATION, { worldPosition: targetPos }, { easing: 'sineOut' }),
                        tween().to(ICON_FLY_DURATION, { scale: targetScale }, { easing: 'sineOut' }),
                    )
                    .call(resolve)
                    .start();
            });
        }));
    }

    private getHucksterWorldPosition(huckster: Huckster) {
        const source = huckster.getPayoutSourceNode();
        if (source?.isValid) {
            return source.getWorldPosition(new Vec3());
        }

        return huckster.node.getWorldPosition(new Vec3());
    }

    private async flyIconsToHuckster(icons: readonly Node[], huckster: Huckster) {
        if (icons.length === 0) {
            return;
        }

        const duration = Math.max(0.05, this.bonusIconFlyToHucksterDuration);
        const getTarget = () => this.getHucksterWorldPosition(huckster);

        await Promise.all(icons.map((icon) => new Promise<void>((resolve) => {
            if (!icon.isValid) {
                resolve();
                return;
            }

            const startPos = icon.getWorldPosition();
            const startTime = performance.now();

            const step = () => {
                if (!icon.isValid) {
                    resolve();
                    return;
                }

                const elapsed = (performance.now() - startTime) / 1000;
                const ratio = Math.min(1, elapsed / duration);
                const easedRatio = 1 - Math.cos((ratio * Math.PI) / 2);
                const target = getTarget();
                const nextPos = new Vec3();
                Vec3.lerp(nextPos, startPos, target, easedRatio);
                icon.setWorldPosition(nextPos);

                if (ratio >= 1) {
                    icon.setWorldPosition(getTarget());
                    resolve();
                    return;
                }

                requestAnimationFrame(step);
            };

            requestAnimationFrame(step);
        })));
    }

    private destroyIcons(icons: readonly Node[]) {
        for (const icon of icons) {
            if (icon?.isValid) {
                icon.destroy();
            }
        }
    }

    private buildPartialSaleChange(change: InventorySaleChange, entryIds: readonly string[]) {
        const idSet = new Set(entryIds);
        const soldEntries = change.soldEntries.filter((entry) => idSet.has(entry.id));

        return {
            ...change,
            soldEntries,
            removedEntryIds: soldEntries.map((entry) => entry.id),
            totalCount: soldEntries.reduce((sum, entry) => sum + entry.count, 0),
        };
    }

    private playSaleAsync(
        panel: InventoryPanel | null,
        change: InventorySaleChange,
        sellTarget: Vec3,
    ) {
        return new Promise<void>((resolve) => {
            if (!panel || change.removedEntryIds.length === 0) {
                resolve();
                return;
            }

            panel.playSale(change, sellTarget, resolve);
        });
    }

    private cancelTimeScaleTween() {
        if (this.timeScaleFrameId !== 0) {
            cancelAnimationFrame(this.timeScaleFrameId);
            this.timeScaleFrameId = 0;
        }
    }

    private easeTimeScaleUnscaled(target: number, durationSeconds: number) {
        this.cancelTimeScaleTween();

        if (durationSeconds <= 0) {
            GameTime.scale = target;
            return Promise.resolve();
        }

        const start = GameTime.scale;
        const startTimestamp = performance.now();

        return new Promise<void>((resolve) => {
            const step = () => {
                const elapsed = (performance.now() - startTimestamp) / 1000;
                const ratio = Math.min(1, elapsed / durationSeconds);
                const easedRatio = Math.sin((ratio * Math.PI) / 2);
                GameTime.scale = start + (target - start) * easedRatio;

                if (ratio >= 1) {
                    GameTime.scale = target;
                    this.timeScaleFrameId = 0;
                    resolve();
                    return;
                }

                this.timeScaleFrameId = requestAnimationFrame(step);
            };

            this.timeScaleFrameId = requestAnimationFrame(step);
        });
    }

    private wait(seconds: number) {
        return new Promise<void>((resolve) => {
            setTimeout(resolve, seconds * 1000);
        });
    }
}
