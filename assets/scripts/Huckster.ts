import {
    _decorator,
    Animation,
    CCFloat,
    CCInteger,
    Collider2D,
    Component,
    Contact2DType,
    Enum,
    ERigidBody2DType,
    IPhysics2DContact,
    instantiate,
    Label,
    Node,
    Prefab,
    RigidBody2D,
    SpriteFrame,
    tween,
    Vec2,
    Vec3,
} from 'cc';
import { Coin } from './Coin';
import { BonusMoneyPlaceholder } from './BonusMoneyPlaceholder';
import { activateSpawnedMoneyNode, prepareMoneyPrefabForSpawn } from './MoneySpawnUtils';
import { InventoryPanel } from './inventory/InventoryPanel';
import { InventoryStore } from './inventory/InventoryStore';
import { ItemCategoryOption, ITEM_CATEGORY_TO_VALUE } from './ItemDatabase';
import { planMoneyBreakdown } from './MoneyBreakdown';
import { ScoreManager } from './ScoreManager';
import { SellBonusOverlay } from './SellBonusOverlay';
import { BribeOverlay } from './BribeOverlay';
import { GameManager } from './GameManager';

const { ccclass, property } = _decorator;

@ccclass('Huckster')
export class Huckster extends Component {
    @property({
        type: Enum(ItemCategoryOption),
        displayName: 'Accepted Category',
        tooltip: 'Категория товаров, которую скупщик покупает',
    })
    acceptedCategory = ItemCategoryOption.Media;

    @property({
        type: Node,
        displayName: 'Sell Trigger',
        tooltip: 'Триггер продажи. Если не назначен, будет найдена дочерняя нода SellTrigger.',
    })
    sellTrigger: Node | null = null;

    @property({
        type: Node,
        displayName: 'Huckster Pers',
        tooltip: 'Персонаж скупщика. Отсюда летят деньги в табло и бонусные монеты.',
    })
    hucksterPers: Node | null = null;

    @property({
        type: [Node],
        displayName: 'Bonus Drop Placeholders',
        tooltip: 'Точки внутри префаба, куда разлетаются бонусные деньги. Если пусто — ищутся ноды MoneyPlaceHolder*.',
    })
    bonusDropPlaceholders: Node[] = [];

    @property({
        type: Prefab,
        displayName: 'Money Coin Prefab (fallback)',
        tooltip: 'Запасной префаб монеты, если на ScoreManager не настроен Money Fly.',
    })
    moneyCoinPrefab: Prefab | null = null;

    @property({
        type: CCFloat,
        displayName: 'Sale Bonus Percent',
        tooltip: 'Постоянный бонус от суммы продажи, который выпадает собираемыми монетами',
    })
    saleBonusPercent = 20;

    @property({
        type: CCInteger,
        displayName: 'Max Bonus Coins',
        tooltip: 'Устарело: бонус теперь разбивается по номиналам как полёт к табло. Оставлено для совместимости.',
    })
    maxBonusCoins = 0;

    @property({
        type: CCFloat,
        displayName: 'Bonus Drop Fly Duration',
        tooltip: 'Сколько секунд бонусная монета летит к плейсхолдеру',
    })
    bonusDropFlyDuration = 0.35;

    @property({
        type: Label,
        displayName: 'Sale Amount Label',
        tooltip: 'Лейбл суммы продажи. Если не назначен, ищется дочерняя нода Label.',
    })
    saleAmountLabel: Label | null = null;

    @property({
        type: Node,
        displayName: 'Sale Feedback Node',
        tooltip: 'Нода с лейблом и анимацией. Скрывается до продажи. Если не назначена — используется нода лейбла.',
    })
    saleFeedbackNode: Node | null = null;

    @property({
        type: Animation,
        displayName: 'Sale Feedback Animation',
        tooltip: 'Анимация при продаже. Если не назначена, ищется на Sale Feedback Node.',
    })
    saleFeedbackAnimation: Animation | null = null;

    @property({
        type: CCFloat,
        displayName: 'Sale Feedback Count Duration',
        tooltip: 'Сколько секунд длится анимация бегущих цифр при добавлении суммы продажи',
    })
    saleFeedbackCountDuration = 0.45;

    private triggerCollider: Collider2D | null = null;
    private selling = false;
    private saleFeedbackDisplayedTotal = 0;
    private saleFeedbackSessionActive = false;
    private saleFeedbackCountFrameId = 0;

    onLoad() {
        if (!this.hucksterPers) {
            this.hucksterPers = this.node.getChildByName('HucksterPers');
        }

        this.refreshBonusPlaceholders();
        this.ensurePlaceholderComponents();
        this.resolveSaleFeedbackReferences();
        this.hideSaleFeedback();
    }

    onEnable() {
        this.bindTrigger();
    }

    onDisable() {
        this.unbindTrigger();
    }

    onDestroy() {
        this.unbindTrigger();
        this.cancelSaleFeedbackCountTween();
        this.saleFeedbackAnimation?.off(Animation.EventType.FINISHED, this.onSaleFeedbackAnimationFinished, this);
    }

    public getPayoutSourceNode() {
        return this.hucksterPers ?? this.node;
    }

    public getMoneyCoinPrefab() {
        return this.moneyCoinPrefab;
    }

    public spawnCollectibleBonusCoins(bonusAmount: number, sourceNode: Node) {
        void this.spawnBonusMoneyCoinsAsync(bonusAmount, sourceNode);
    }

    public spawnCollectibleBonusCoinsAsync(bonusAmount: number, sourceNode: Node) {
        return this.spawnBonusMoneyCoinsAsync(bonusAmount, sourceNode);
    }

    public spawnPercentBonusCoins(basePrice: number, sourceNode: Node) {
        const bonusAmount = Math.floor(basePrice * (this.saleBonusPercent / 100));
        if (bonusAmount > 0) {
            void this.spawnBonusMoneyCoinsAsync(bonusAmount, sourceNode);
        }
    }

    public spawnPercentBonusCoinsAsync(basePrice: number, sourceNode: Node) {
        const bonusAmount = Math.floor(basePrice * (this.saleBonusPercent / 100));
        if (bonusAmount <= 0) {
            return Promise.resolve();
        }

        return this.spawnBonusMoneyCoinsAsync(bonusAmount, sourceNode);
    }

    public showSaleFeedback(amount: number) {
        if (amount <= 0) {
            return;
        }

        this.resolveSaleFeedbackReferences();
        this.saleFeedbackDisplayedTotal = amount;
        this.updateSaleFeedbackLabel(amount);
        this.revealSaleFeedback();
    }

    public beginSaleFeedbackSession() {
        this.saleFeedbackSessionActive = true;
        this.saleFeedbackDisplayedTotal = 0;
        this.cancelSaleFeedbackCountTween();
        this.hideSaleFeedback();
    }

    public endSaleFeedbackSession() {
        this.saleFeedbackSessionActive = false;
        this.cancelSaleFeedbackCountTween();
        this.hideSaleFeedback();
        this.saleFeedbackDisplayedTotal = 0;
    }

    public addSaleFeedback(amount: number) {
        if (amount <= 0) {
            return Promise.resolve();
        }

        this.resolveSaleFeedbackReferences();

        const feedbackNode = this.saleFeedbackNode;
        if (!feedbackNode?.isValid) {
            return Promise.resolve();
        }

        feedbackNode.active = true;
        this.playSaleFeedbackAnimation();

        const from = this.saleFeedbackDisplayedTotal;
        const to = from + amount;
        this.saleFeedbackDisplayedTotal = to;

        return this.animateSaleFeedbackCount(from, to);
    }

    private revealSaleFeedback() {
        const feedbackNode = this.saleFeedbackNode;
        if (!feedbackNode?.isValid) {
            return;
        }

        feedbackNode.active = true;
        this.playSaleFeedbackAnimation();
    }

    private playSaleFeedbackAnimation() {
        const animation = this.saleFeedbackAnimation;
        if (!animation) {
            return;
        }

        animation.off(Animation.EventType.FINISHED, this.onSaleFeedbackAnimationFinished, this);
        animation.stop();
        animation.play();

        if (!this.saleFeedbackSessionActive) {
            animation.once(Animation.EventType.FINISHED, this.onSaleFeedbackAnimationFinished, this);
        }
    }

    private updateSaleFeedbackLabel(amount: number) {
        if (this.saleAmountLabel) {
            this.saleAmountLabel.string = `+${Math.max(0, Math.floor(amount))}₽`;
        }
    }

    private animateSaleFeedbackCount(from: number, to: number) {
        this.cancelSaleFeedbackCountTween();

        const duration = Math.max(0.05, this.saleFeedbackCountDuration);
        const startTimestamp = performance.now();

        return new Promise<void>((resolve) => {
            const step = () => {
                const elapsed = (performance.now() - startTimestamp) / 1000;
                const ratio = Math.min(1, elapsed / duration);
                const easedRatio = 1 - Math.cos((ratio * Math.PI) / 2);
                const value = from + (to - from) * easedRatio;
                this.updateSaleFeedbackLabel(value);

                if (ratio >= 1) {
                    this.updateSaleFeedbackLabel(to);
                    this.saleFeedbackCountFrameId = 0;
                    resolve();
                    return;
                }

                this.saleFeedbackCountFrameId = requestAnimationFrame(step);
            };

            this.saleFeedbackCountFrameId = requestAnimationFrame(step);
        });
    }

    private cancelSaleFeedbackCountTween() {
        if (this.saleFeedbackCountFrameId !== 0) {
            cancelAnimationFrame(this.saleFeedbackCountFrameId);
            this.saleFeedbackCountFrameId = 0;
        }
    }

    private resolveSaleFeedbackReferences() {
        if (!this.saleAmountLabel) {
            const labelNode = this.node.getChildByName('Label');
            this.saleAmountLabel = labelNode?.getComponent(Label) ?? null;
        }

        if (!this.saleFeedbackNode) {
            this.saleFeedbackNode = this.saleAmountLabel?.node ?? null;
        }

        if (!this.saleFeedbackAnimation && this.saleFeedbackNode?.isValid) {
            this.saleFeedbackAnimation = this.saleFeedbackNode.getComponent(Animation)
                ?? this.saleFeedbackNode.getComponentInChildren(Animation);
        }
    }

    private hideSaleFeedback() {
        this.resolveSaleFeedbackReferences();
        if (this.saleFeedbackNode?.isValid) {
            this.saleFeedbackNode.active = false;
        }
    }

    private onSaleFeedbackAnimationFinished() {
        if (this.saleFeedbackSessionActive) {
            return;
        }

        this.hideSaleFeedback();
    }

    private bindTrigger() {
        this.unbindTrigger();

        const triggerNode = this.sellTrigger ?? this.node.getChildByName('SellTrigger');
        this.triggerCollider = triggerNode?.getComponent(Collider2D) ?? null;
        this.triggerCollider?.on(Contact2DType.BEGIN_CONTACT, this.onSellTriggerContact, this);
    }

    private unbindTrigger() {
        this.triggerCollider?.off(Contact2DType.BEGIN_CONTACT, this.onSellTriggerContact, this);
        this.triggerCollider = null;
    }

    private onSellTriggerContact(selfCollider: Collider2D, otherCollider: Collider2D, contact: IPhysics2DContact | null) {
        void selfCollider;
        void contact;

        if (this.selling) return;
        if (otherCollider.node.name !== 'Player') return;
        if (BribeOverlay.isActive || GameManager.isGamePaused) return;

        this.selling = true;
        const category = ITEM_CATEGORY_TO_VALUE[this.acceptedCategory];
        const overlay = SellBonusOverlay.getInstance();
        if (!overlay) {
            console.warn('[Huckster] SellBonusOverlay not found in scene.');
            this.selling = false;
            return;
        }

        void overlay.runSale(this, category).catch((error) => {
            console.error('[Huckster] Sale sequence failed:', error);
        }).finally(() => {
            this.selling = false;
        });
    }

    private spawnBonusMoneyCoinsAsync(bonusAmount: number, sourceNode: Node) {
        if (!sourceNode?.isValid || bonusAmount <= 0) {
            return Promise.resolve();
        }

        const moneyFly = this.resolveMoneyFly();
        const pieces = moneyFly?.planBreakdown(bonusAmount)
            ?? planMoneyBreakdown(bonusAmount, []);

        if (pieces.length === 0) {
            return Promise.resolve();
        }

        if (!moneyFly?.moneyVisualPrefab && !this.moneyCoinPrefab) {
            console.warn('[Huckster] Bonus drop skipped: no Money prefab configured.');
            return Promise.resolve();
        }

        const placeholders = this.allocateBonusPlaceholders(pieces.length);
        if (placeholders.length === 0) {
            console.warn('[Huckster] Bonus drop skipped: no MoneyPlaceHolder nodes found.');
            return Promise.resolve();
        }

        const spawnPromises: Promise<void>[] = [];
        for (let index = 0; index < pieces.length; index += 1) {
            const piece = pieces[index];
            const placeholder = placeholders[Math.min(index, placeholders.length - 1)];
            spawnPromises.push(this.spawnBonusCoinAsync(
                sourceNode,
                placeholder,
                piece.amount,
                piece.sprite,
            ));
        }

        return Promise.all(spawnPromises).then(() => undefined);
    }

    private spawnBonusCoinAsync(
        sourceNode: Node,
        placeholder: BonusMoneyPlaceholder,
        amount: number,
        spriteFrame: SpriteFrame | null,
    ) {
        if (!placeholder?.isValid || amount <= 0) {
            return Promise.resolve();
        }

        const placeholderNode = placeholder.node;

        const moneyFly = this.resolveMoneyFly();
        const coinRoot = moneyFly?.createCollectibleMoneyVisual(amount, spriteFrame)
            ?? this.createFallbackBonusCoin(amount);

        if (!coinRoot) {
            placeholder.release();
            return Promise.resolve();
        }

        const container = this.node.parent ?? this.node;
        coinRoot.setParent(container);
        coinRoot.walk((child) => {
            child.layer = container.layer;
        });
        coinRoot.setSiblingIndex(container.children.length - 1);
        coinRoot.setWorldPosition(sourceNode.getWorldPosition());

        this.setCoinPickupEnabled(coinRoot, false);
        activateSpawnedMoneyNode(coinRoot);

        const targetPos = placeholderNode.getWorldPosition(new Vec3());
        return new Promise<void>((resolve) => {
            tween(coinRoot)
                .to(this.bonusDropFlyDuration, { worldPosition: targetPos }, { easing: 'sineOut' })
                .call(() => {
                    if (coinRoot.isValid) {
                        placeholder.occupy(coinRoot);
                        this.setCoinPickupEnabled(coinRoot, true);
                    } else {
                        placeholder.release();
                    }
                    resolve();
                })
                .start();
        });
    }

    private createFallbackBonusCoin(amount: number) {
        if (!this.moneyCoinPrefab) {
            return null;
        }

        const coinRoot = instantiate(this.moneyCoinPrefab);
        prepareMoneyPrefabForSpawn(coinRoot);
        const coin = this.resolveCoinComponent(coinRoot);
        coin?.configureMoneyDrop(amount);
        return coinRoot;
    }

    private resolveMoneyFly() {
        const fromScore = ScoreManager.instance?.moneyFly;
        if (fromScore?.isValid) {
            return fromScore;
        }

        return null;
    }

    private spawnBonusMoneyCoins(bonusAmount: number, sourceNode: Node) {
        void this.spawnBonusMoneyCoinsAsync(bonusAmount, sourceNode);
    }

    private spawnBonusCoin(sourceNode: Node, placeholder: BonusMoneyPlaceholder, amount: number) {
        void this.spawnBonusCoinAsync(sourceNode, placeholder, amount, null);
    }

    private ensurePlaceholderComponents() {
        for (const node of this.resolveBonusPlaceholderNodes()) {
            if (!node.getComponent(BonusMoneyPlaceholder)) {
                node.addComponent(BonusMoneyPlaceholder);
            }
        }
    }

    private getPlaceholderComponents() {
        this.ensurePlaceholderComponents();
        return this.resolveBonusPlaceholderNodes()
            .map((node) => node.getComponent(BonusMoneyPlaceholder))
            .filter((placeholder): placeholder is BonusMoneyPlaceholder => !!placeholder?.isValid);
    }

    private allocateBonusPlaceholders(pieceCount: number) {
        const all = this.getPlaceholderComponents();
        if (all.length === 0 || pieceCount <= 0) {
            return [];
        }

        const free = all.filter((placeholder) => !placeholder.isOccupied);
        const occupied = all.filter((placeholder) => placeholder.isOccupied);
        const allocated: BonusMoneyPlaceholder[] = [];

        for (let index = 0; index < pieceCount; index += 1) {
            const nextFree = free.shift();
            if (nextFree) {
                nextFree.reserve();
                allocated.push(nextFree);
                continue;
            }

            if (occupied.length === 0) {
                break;
            }

            allocated.push(occupied[index % occupied.length]);
        }

        return allocated;
    }

    private refreshBonusPlaceholders() {
        const assigned = this.bonusDropPlaceholders.filter((node) => node?.isValid);
        if (assigned.length > 0) {
            this.bonusDropPlaceholders = assigned;
            return;
        }

        this.bonusDropPlaceholders = this.findMoneyPlaceholderNodes();
    }

    private resolveBonusPlaceholderNodes() {
        const assigned = this.bonusDropPlaceholders.filter((node) => node?.isValid);
        if (assigned.length > 0) {
            return assigned;
        }

        return this.findMoneyPlaceholderNodes();
    }

    private resolveBonusPlaceholders() {
        return this.resolveBonusPlaceholderNodes();
    }

    private findMoneyPlaceholderNodes() {
        const placeholders: Node[] = [];
        this.node.walk((child) => {
            if (child !== this.node && child.name.includes('MoneyPlaceHolder')) {
                placeholders.push(child);
            }
        });
        return placeholders;
    }

    private resolveCoinComponent(coinRoot: Node) {
        return coinRoot.getComponent(Coin) ?? coinRoot.getComponentInChildren(Coin);
    }

    private setCoinPickupEnabled(coinNode: Node, enabled: boolean) {
        const coin = this.resolveCoinComponent(coinNode);
        if (coin) {
            coin.enabled = enabled;
        }

        for (const collider of coinNode.getComponentsInChildren(Collider2D)) {
            collider.enabled = enabled;
            if (enabled) {
                collider.sensor = true;
            }
        }

        for (const rigidBody of coinNode.getComponentsInChildren(RigidBody2D)) {
            if (!enabled) {
                rigidBody.enabled = false;
                continue;
            }

            rigidBody.enabled = true;
            rigidBody.type = ERigidBody2DType.Static;
            rigidBody.gravityScale = 0;
            rigidBody.linearVelocity = new Vec2(0, 0);
            rigidBody.angularVelocity = 0;
            rigidBody.wakeUp();
        }
    }
}
