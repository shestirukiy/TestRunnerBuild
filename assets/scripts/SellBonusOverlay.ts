import {
    _decorator,
    Animation,
    assetManager,
    CCFloat,
    Component,
    find,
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
import { GameManager } from './GameManager';
import { GameTime } from './GameTime';
import type { Huckster } from './Huckster';
import { IconOutlineCopies } from './IconOutlineCopies';
import { InventoryPanel } from './inventory/InventoryPanel';
import { InventoryStore } from './inventory/InventoryStore';
import { SaleRules } from './inventory/SaleRules';
import type { InventoryEntry, InventoryMove, InventorySaleChange, OverlaySellGroup } from './inventory/InventoryTypes';
import type { ItemCategory } from './ItemDatabase';
import { LootProgression } from './LootProgression';
import { ScoreManager } from './ScoreManager';

const { ccclass, property } = _decorator;

const ICON_FLY_DURATION = 0.35;

const OVERLAY_UI_GROUP = { name: 'Overlay UI', id: 'overlayUi', displayOrder: 0 };
const SALE_SLOW_MO_GROUP = { name: 'Слоумо', id: 'saleSlowMo', displayOrder: 1 };
const REGULAR_SALE_GROUP = { name: 'Обычная продажа', id: 'regularSale', displayOrder: 2 };
const BONUS_SALE_GROUP = { name: 'Бонусная продажа', id: 'bonusSale', displayOrder: 3 };

@ccclass('SellBonusOverlay')
export class SellBonusOverlay extends Component {
    public static isActive = false;
    public static instance: SellBonusOverlay | null = null;

    public static getInstance(): SellBonusOverlay | null {
        if (SellBonusOverlay.instance?.isValid) {
            return SellBonusOverlay.instance;
        }

        const candidates = [
            find('Canvas/OverlaySell'),
            find('OverlaySell'),
        ];

        for (const candidate of candidates) {
            const overlay = candidate?.getComponent(SellBonusOverlay);
            if (overlay?.isValid) {
                SellBonusOverlay.instance = overlay;
                return overlay;
            }
        }

        return null;
    }

    @property({ type: Label, group: OVERLAY_UI_GROUP })
    multiplierLabel: Label | null = null;

    @property({ type: Label, group: OVERLAY_UI_GROUP })
    bonusAmountLabel: Label | null = null;

    @property({ type: Node, group: OVERLAY_UI_GROUP })
    bonusItemContainer: Node | null = null;

    @property({ type: Node, group: OVERLAY_UI_GROUP })
    tapBlocker: Node | null = null;

    @property({ type: Animation, group: OVERLAY_UI_GROUP })
    rootAnimation: Animation | null = null;

    @property({
        type: CCFloat,
        group: SALE_SLOW_MO_GROUP,
        displayName: 'Scale',
        tooltip: 'Скорость игры на время всей продажи (0.35 = 35% от обычной)',
    })
    slowMoScale = 0.35;

    @property({
        type: CCFloat,
        group: SALE_SLOW_MO_GROUP,
        displayName: 'Ease In',
        tooltip: 'Плавный вход в слоумо в начале продажи (секунды реального времени)',
    })
    slowMoEaseIn = 0.3;

    @property({
        type: CCFloat,
        group: SALE_SLOW_MO_GROUP,
        displayName: 'Ease Out',
        tooltip: 'Плавный выход из слоумо после всех этапов продажи (секунды реального времени)',
    })
    slowMoEaseOut = 0.35;

    @property({
        type: CCFloat,
        group: REGULAR_SALE_GROUP,
        displayName: 'Delay Before Bonus',
        tooltip: 'Пауза после обычной продажи перед бонусным этапом (секунды реального времени)',
    })
    regularToBonusDelay = 0;

    @property({
        type: CCFloat,
        group: BONUS_SALE_GROUP,
        displayName: 'Display Duration',
        tooltip: 'Сколько секунд показывается бонус-экран',
    })
    displayDuration = 2;

    @property({
        type: CCFloat,
        group: BONUS_SALE_GROUP,
        displayName: 'Slot Spacing',
        tooltip: 'Расстояние между иконками в BonusItemContainer, если слоты не заданы вручную',
    })
    bonusSlotSpacing = 254;

    @property({
        type: CCFloat,
        group: BONUS_SALE_GROUP,
        displayName: 'Slot Y',
        tooltip: 'Локальная Y-позиция иконок в BonusItemContainer',
    })
    bonusSlotLocalY = 39;

    @property({
        type: CCFloat,
        group: BONUS_SALE_GROUP,
        displayName: 'Icon Arrival Scale',
        tooltip: 'Во сколько раз увеличить иконку при полёте на бонус-экран (1 = как в инвентаре)',
    })
    bonusIconArrivalScale = 1;

    @property({
        type: CCFloat,
        group: BONUS_SALE_GROUP,
        displayName: 'Icon Fly To Huckster Duration',
        tooltip: 'Сколько секунд иконки летят из инвентаря к скупщику',
    })
    bonusIconFlyToHucksterDuration = 0.4;

    @property({
        type: CCFloat,
        group: BONUS_SALE_GROUP,
        displayName: 'Icon Fly From Huckster Duration',
        tooltip: 'Сколько секунд иконки летят от скупщика на бонус-экран',
    })
    bonusIconFlyFromHucksterDuration = 0.4;

    @property({
        type: CCFloat,
        group: BONUS_SALE_GROUP,
        displayName: 'Icon Fly To Huckster From Bonus Duration',
        tooltip: 'Сколько секунд иконки летят с бонус-экрана обратно к скупщику',
    })
    bonusIconFlyBonusToHucksterDuration = 0.4;

    @property({
        type: CCFloat,
        group: BONUS_SALE_GROUP,
        displayName: 'Payout Delay',
        tooltip: 'Задержка после прилёта иконок к скупщику, перед выдачей бонусных монет',
    })
    bonusPayoutDelay = 0;

    private waitResolve: (() => void) | null = null;
    private runtimeBonusSlots: Node[] = [];
    private timeScaleFrameId = 0;
    private timeScaleTweenResolve: (() => void) | null = null;
    private saleSessionId = 0;
    private slowMoOwnerSessionId = 0;
    private activeHuckster: Huckster | null = null;
    private sessionFlyingIcons: Node[] = [];

    public static abortIfActive() {
        SellBonusOverlay.getInstance()?.abortSaleSession();
    }

    public abortSaleSession() {
        const abortedSessionId = this.saleSessionId;
        this.saleSessionId++;
        this.restoreSlowMoForSession(abortedSessionId);
        this.cancelTimeScaleTween();
        this.finishWait();
        this.hideOverlay();
        this.destroySessionFlyingIcons();
        this.clearRuntimeBonusSlots();
        void InventoryPanel.getInstance()?.forceResyncFromStoreAsync();
        this.endSaleSession(this.activeHuckster);
    }

    onLoad() {
        SellBonusOverlay.instance = this;
        this.node.active = false;
        this.resolveReferences();
    }

    onDestroy() {
        if (SellBonusOverlay.instance === this) {
            SellBonusOverlay.instance = null;
        }
    }

    onEnable() {
        input.on(Input.EventType.TOUCH_START, this.onTapSkip, this);
        input.on(Input.EventType.MOUSE_DOWN, this.onTapSkip, this);
    }

    onDisable() {
        input.off(Input.EventType.TOUCH_START, this.onTapSkip, this);
        input.off(Input.EventType.MOUSE_DOWN, this.onTapSkip, this);

        if (SellBonusOverlay.isActive) {
            this.abortSaleSession();
            return;
        }

        this.cancelTimeScaleTween();
        GameTime.reset();
    }

    public async runSale(huckster: Huckster, category: ItemCategory) {
        const plan = InventoryStore.planCategorySale(category);
        if (plan.soldEntries.length === 0) {
            return;
        }

        const sessionId = ++this.saleSessionId;
        this.activeHuckster = huckster;
        SellBonusOverlay.isActive = true;
        huckster.beginSaleFeedbackSession();
        GameManager.getPlayer()?.clearSpeedPenaltyState();

        const panel = InventoryPanel.getInstance();
        let overlayCloneSets: Array<{ group: OverlaySellGroup; icons: Node[] }> = [];
        let committedPayout = 0;
        const payoutGranted = { value: false };
        let payoutVisualStarted = false;
        this.sessionFlyingIcons = [];

        try {
            overlayCloneSets = await Promise.all(plan.overlayGroups.map(async (group) => ({
                group,
                icons: await this.createFlyingIcons(panel, group),
            })));
            for (const set of overlayCloneSets) {
                this.trackFlyingIcons(set.icons);
            }

            if (!this.isSaleSessionActive(sessionId)) {
                return;
            }

            const saleResult = InventoryStore.sellByCategoryWithChange(category);
            const change = saleResult.change;
            const sourceNode = huckster.getPayoutSourceNode();
            const overlayEntryIds = new Set(plan.overlayGroups.flatMap((group) => group.entryIds));
            committedPayout = change.basePrice;
            this.grantSalePayout(committedPayout, payoutGranted);

            const playPayoutVisualOnce = () => {
                if (payoutVisualStarted || committedPayout <= 0) {
                    return;
                }

                payoutVisualStarted = true;
                void this.playSalePayoutVisualAsync(sourceNode, committedPayout);
            };

            const regularChange = this.buildPartialSaleChange(change, plan.regularEntryIds);
            const hasRegularSale = regularChange.removedEntryIds.length > 0;
            const hasBonusSale = overlayCloneSets.length > 0;
            const useSlowMo = hasRegularSale || hasBonusSale;
            const regularPrice = this.calcEntriesPrice(regularChange.soldEntries);

            if (useSlowMo) {
                await this.easeTimeScaleUnscaled(this.slowMoScale, this.slowMoEaseIn);

                if (this.isSaleSessionActive(sessionId)) {
                    this.claimSlowMoForSession(sessionId);
                }
            }

            if (!this.isSaleSessionActive(sessionId)) {
                return;
            }

            let layoutShiftDone = false;
            const maybeLayoutShift = async () => {
                if (layoutShiftDone) {
                    return;
                }

                if (change.layoutMoves.length > 0) {
                    await this.playSaleLayoutShiftAsync(panel, change.layoutMoves);
                } else {
                    await panel?.syncFromStoreAsync();
                }

                layoutShiftDone = true;
            };

            if (hasRegularSale) {
                await this.playSaleAsync(panel, regularChange, this.getHucksterWorldPosition(huckster));

                if (!this.isSaleSessionActive(sessionId)) {
                    return;
                }

                playPayoutVisualOnce();
                await huckster.addSaleFeedback(regularPrice);
            }

            if (!this.isSaleSessionActive(sessionId)) {
                return;
            }

            // Убрать проданные иконки и сразу сдвинуть оставшиеся влево,
            // не дожидаясь конца бонусной анимации (иначе дырки залипают при abort).
            this.purgeSoldInventoryIcons(panel, change.removedEntryIds);
            await maybeLayoutShift();

            if (!this.isSaleSessionActive(sessionId)) {
                return;
            }

            if (hasRegularSale && hasBonusSale && this.regularToBonusDelay > 0) {
                await this.wait(this.regularToBonusDelay);
            }

            for (const { group, icons } of overlayCloneSets) {
                if (!this.isSaleSessionActive(sessionId)) {
                    return;
                }

                await this.playOverlayGroup(group, icons, huckster, panel);
            }

            if (!this.isSaleSessionActive(sessionId)) {
                return;
            }

            for (const entryId of overlayEntryIds) {
                panel?.removeIconByEntryId(entryId);
            }

            this.purgeSoldInventoryIcons(panel, change.removedEntryIds);
            await panel?.syncFromStoreAsync();

            playPayoutVisualOnce();

            if (!this.isSaleSessionActive(sessionId)) {
                return;
            }

            if (useSlowMo && this.slowMoOwnerSessionId === sessionId) {
                await this.easeTimeScaleUnscaled(1, this.slowMoEaseOut);
                this.releaseSlowMoForSession(sessionId);
            }
        } catch (error) {
            console.error('[SellBonusOverlay] Sale sequence failed:', error);
            this.hideOverlay();
            this.restoreSlowMoForSession(sessionId);
            this.cancelTimeScaleTween();
            GameTime.reset();
        } finally {
            this.destroySessionFlyingIcons();
            this.clearRuntimeBonusSlots();
            this.grantSalePayout(committedPayout, payoutGranted);
            if (payoutGranted.value && !payoutVisualStarted && committedPayout > 0) {
                ScoreManager.instance?.revealScore(committedPayout);
            }

            try {
                await InventoryPanel.getInstance()?.forceResyncFromStoreAsync();
            } catch (syncError) {
                console.warn('[SellBonusOverlay] Inventory resync after sale failed:', syncError);
            }

            this.restoreSlowMoForSession(sessionId);

            if (sessionId === this.saleSessionId) {
                this.endSaleSession(huckster);
            }
        }
    }

    private grantSalePayout(amount: number, granted: { value: boolean }) {
        if (granted.value || amount <= 0) {
            return;
        }

        const scoreManager = ScoreManager.instance;
        if (!scoreManager) {
            console.warn('[SellBonusOverlay] ScoreManager not found, sale payout skipped.');
            return;
        }

        scoreManager.creditScore(amount);
        LootProgression.addSoldAmount(amount);
        granted.value = true;
    }

    private isSaleSessionActive(sessionId: number) {
        return sessionId === this.saleSessionId && this.isValid;
    }

    private endSaleSession(huckster: Huckster | null) {
        if (huckster?.isValid) {
            huckster.endSaleFeedbackSession();
        }

        if (this.activeHuckster === huckster) {
            this.activeHuckster = null;
        }

        this.slowMoOwnerSessionId = 0;
        this.cancelTimeScaleTween();
        GameTime.reset();
        GameManager.getPlayer()?.clearSpeedPenaltyState();
        SellBonusOverlay.isActive = false;
    }

    private claimSlowMoForSession(sessionId: number) {
        this.slowMoOwnerSessionId = sessionId;
    }

    private releaseSlowMoForSession(sessionId: number) {
        if (this.slowMoOwnerSessionId === sessionId) {
            this.slowMoOwnerSessionId = 0;
        }
    }

    private restoreSlowMoForSession(sessionId: number) {
        if (this.slowMoOwnerSessionId !== sessionId) {
            return;
        }

        this.cancelTimeScaleTween();
        GameTime.reset();
        this.slowMoOwnerSessionId = 0;
    }

    private async playOverlayGroup(
        group: OverlaySellGroup,
        flyingIcons: readonly Node[],
        huckster: Huckster,
        panel: InventoryPanel | null,
    ) {
        this.removeInventoryIconsForBonus(panel, group.entryIds);

        await this.flyIconsToHuckster(flyingIcons, huckster);
        this.hideFlyingIcons(flyingIcons);

        const groupPrice = group.groupBase;
        await huckster.addSaleFeedback(groupPrice);

        this.prepareOverlayRoot();
        const slots = this.resolveBonusSlotTargets(flyingIcons.length);
        this.hideBonusSlotVisuals(slots);
        this.revealFlyingIconsAtHuckster(flyingIcons, huckster);
        await this.flyIconsFromHucksterToBonusSlots(flyingIcons, huckster, slots);
        this.attachIconsToSlots(flyingIcons, slots);

        await this.showOverlay(group);

        this.detachIconsForFlight(flyingIcons, panel?.getStableLayer() ?? null);
        this.hideOverlay();
        await this.flyIconsToHuckster(flyingIcons, huckster, this.bonusIconFlyBonusToHucksterDuration);
        this.hideFlyingIcons(flyingIcons);
        this.destroyIcons(flyingIcons);

        if (this.bonusPayoutDelay > 0) {
            await this.wait(this.bonusPayoutDelay);
        }

        await this.grantOverlayReward(huckster, group);
    }

    private grantOverlayReward(huckster: Huckster, group: OverlaySellGroup) {
        LootProgression.addSoldAmount(group.bonusAmount);
        this.applySaleSpeedBoostFromGroup(group);
        return huckster.spawnCollectibleBonusCoinsAsync(
            group.bonusAmount,
            huckster.getPayoutSourceNode(),
        );
    }

    private applySaleSpeedBoostFromGroup(group: OverlaySellGroup) {
        const manager = GameManager.getInstance();
        const player = GameManager.getPlayer();
        if (!manager || !player) {
            return;
        }

        const boost = manager.resolveSaleSpeedBoost(group.groupSize);
        if (!boost) {
            return;
        }

        const alreadyBoosted = player.getSaleBoostMultiplier() > 1;
        const duration = alreadyBoosted
            ? boost.duration + manager.getSaleSpeedBoostExtraGroupDuration()
            : boost.duration;
        player.applySaleSpeedBoost(boost.multiplier, duration);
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

    private removeInventoryIconsForBonus(panel: InventoryPanel | null, entryIds: readonly string[]) {
        for (const entryId of entryIds) {
            panel?.removeIconByEntryId(entryId);
        }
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

            // Сразу убираем оригинал из инвентаря: иначе при abort/раннем выходе
            // стор уже продан, а иконки-призраки остаются в слотах.
            if (fallbackSource) {
                source.destroy();
            } else {
                panel?.removeIconByEntryId(entry.id);
            }
        }

        return icons;
    }

    private trackFlyingIcons(icons: readonly Node[]) {
        for (const icon of icons) {
            if (icon?.isValid) {
                this.sessionFlyingIcons.push(icon);
            }
        }
    }

    private destroySessionFlyingIcons() {
        for (const icon of this.sessionFlyingIcons) {
            if (!icon?.isValid) {
                continue;
            }

            Tween.stopAllByTarget(icon);
            icon.getComponent(IconOutlineCopies)?.disposeOutlineRoot();
            icon.destroy();
        }

        this.sessionFlyingIcons.length = 0;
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

    private calcEntriesPrice(entries: readonly InventoryEntry[]) {
        return SaleRules.calcRegularSalePrice(entries);
    }

    private async flyIconsFromHucksterToBonusSlots(
        icons: readonly Node[],
        huckster: Huckster,
        slots: readonly Node[],
    ) {
        if (icons.length === 0) {
            return;
        }

        const hucksterPos = this.getHucksterWorldPosition(huckster);
        const duration = Math.max(0.05, this.bonusIconFlyFromHucksterDuration);
        const scaleFactor = Math.max(0.01, this.bonusIconArrivalScale);

        await Promise.all(icons.map((icon, index) => {
            const slot = slots[index] ?? slots[slots.length - 1];
            if (!icon?.isValid) {
                return this.wait(duration);
            }

            if (!slot?.isValid) {
                return this.wait(duration);
            }

            icon.setWorldPosition(hucksterPos);

            const targetPos = slot.getWorldPosition(new Vec3());
            const targetScale = icon.scale.clone().multiplyScalar(scaleFactor);

            return new Promise<void>((resolve) => {
                Tween.stopAllByTarget(icon);
                tween(icon)
                    .parallel(
                        tween().to(duration, { worldPosition: targetPos }, { easing: 'sineOut' }),
                        tween().to(duration, { scale: targetScale }, { easing: 'sineOut' }),
                    )
                    .call(resolve)
                    .start();
            });
        }));
    }

    private async flyIconsToHuckster(
        icons: readonly Node[],
        huckster: Huckster,
        durationSeconds = this.bonusIconFlyToHucksterDuration,
    ) {
        if (icons.length === 0) {
            return;
        }

        const duration = Math.max(0.05, durationSeconds);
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

    private hideFlyingIcons(icons: readonly Node[]) {
        for (const icon of icons) {
            if (!icon?.isValid) {
                continue;
            }

            Tween.stopAllByTarget(icon);
            icon.active = false;
        }
    }

    private revealFlyingIconsAtHuckster(icons: readonly Node[], huckster: Huckster) {
        const hucksterPos = this.getHucksterWorldPosition(huckster);

        for (const icon of icons) {
            if (!icon?.isValid) {
                continue;
            }

            icon.setWorldPosition(hucksterPos);
            icon.active = true;
        }
    }

    private destroyIcons(icons: readonly Node[]) {
        for (const icon of icons) {
            if (!icon?.isValid) {
                continue;
            }

            icon.getComponent(IconOutlineCopies)?.disposeOutlineRoot();
            icon.destroy();
        }
    }

    private purgeSoldInventoryIcons(panel: InventoryPanel | null, entryIds: readonly string[]) {
        for (const entryId of entryIds) {
            panel?.removeIconByEntryId(entryId);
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

    private playSalePayoutVisualAsync(sourceNode: Node, amount: number) {
        const scoreManager = ScoreManager.instance;
        if (!scoreManager) {
            return Promise.resolve();
        }

        return scoreManager.playSalePayoutVisualFromAsync(sourceNode, amount);
    }

    private playSalePayoutAsync(sourceNode: Node, amount: number, huckster: Huckster) {
        void huckster;
        const scoreManager = ScoreManager.instance;
        if (!scoreManager) {
            return Promise.resolve();
        }

        return scoreManager.playSalePayoutFromAsync(sourceNode, amount);
    }

    private playSaleLayoutShiftAsync(panel: InventoryPanel | null, moves: readonly InventoryMove[]) {
        return new Promise<void>((resolve) => {
            if (!panel || moves.length === 0) {
                resolve();
                return;
            }

            panel.playSaleLayoutShift(moves, resolve);
        });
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

        if (this.timeScaleTweenResolve) {
            const resolve = this.timeScaleTweenResolve;
            this.timeScaleTweenResolve = null;
            resolve();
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
            this.timeScaleTweenResolve = resolve;

            const step = () => {
                const elapsed = (performance.now() - startTimestamp) / 1000;
                const ratio = Math.min(1, elapsed / durationSeconds);
                const easedRatio = Math.sin((ratio * Math.PI) / 2);
                GameTime.scale = start + (target - start) * easedRatio;

                if (ratio >= 1) {
                    GameTime.scale = target;
                    this.timeScaleFrameId = 0;
                    if (this.timeScaleTweenResolve === resolve) {
                        this.timeScaleTweenResolve = null;
                    }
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
