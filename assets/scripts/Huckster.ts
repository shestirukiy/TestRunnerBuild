import {
    _decorator,
    CCFloat,
    CCInteger,
    Collider2D,
    Component,
    Contact2DType,
    Enum,
    ERigidBody2DType,
    IPhysics2DContact,
    instantiate,
    Node,
    Prefab,
    RigidBody2D,
    tween,
    Vec2,
    Vec3,
} from 'cc';
import { Coin } from './Coin';
import { activateSpawnedMoneyNode, prepareMoneyPrefabForSpawn } from './MoneySpawnUtils';
import { InventoryPanel } from './inventory/InventoryPanel';
import { InventoryStore } from './inventory/InventoryStore';
import { ItemCategoryOption, ITEM_CATEGORY_TO_VALUE } from './ItemDatabase';
import { SellBonusOverlay } from './SellBonusOverlay';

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
        displayName: 'Money Coin Prefab',
        tooltip: 'Префаб монеты для визуала выплаты и бонусных дропов',
    })
    moneyCoinPrefab: Prefab | null = null;

    @property({
        type: SellBonusOverlay,
        displayName: 'Sell Bonus Overlay',
        tooltip: 'Бонус-экран продажи для троек и более одинаковых предметов',
    })
    sellBonusOverlay: SellBonusOverlay | null = null;

    @property({
        type: CCFloat,
        displayName: 'Sale Bonus Percent',
        tooltip: 'Постоянный бонус от суммы продажи, который выпадает собираемыми монетами',
    })
    saleBonusPercent = 20;

    @property({
        type: CCInteger,
        displayName: 'Max Bonus Coins',
        tooltip: 'На сколько монет делится бонусная выплата',
    })
    maxBonusCoins = 5;

    @property({
        type: CCFloat,
        displayName: 'Payout Fly Duration',
        tooltip: 'Сколько секунд основная выплата летит в табло',
    })
    payoutFlyDuration = 0.35;

    @property({
        type: CCFloat,
        displayName: 'Bonus Drop Fly Duration',
        tooltip: 'Сколько секунд бонусная монета летит к плейсхолдеру',
    })
    bonusDropFlyDuration = 0.35;

    private triggerCollider: Collider2D | null = null;
    private selling = false;

    onLoad() {
        if (!this.hucksterPers) {
            this.hucksterPers = this.node.getChildByName('HucksterPers');
        }

        if (!this.sellBonusOverlay) {
            this.sellBonusOverlay = this.node.scene?.getComponentInChildren(SellBonusOverlay) ?? null;
        }

        this.refreshBonusPlaceholders();
    }

    onEnable() {
        this.bindTrigger();
    }

    onDisable() {
        this.unbindTrigger();
    }

    onDestroy() {
        this.unbindTrigger();
    }

    public getPayoutSourceNode() {
        return this.hucksterPers ?? this.node;
    }

    public getMoneyCoinPrefab() {
        return this.moneyCoinPrefab;
    }

    public getPayoutFlyDuration() {
        return this.payoutFlyDuration;
    }

    public spawnCollectibleBonusCoins(bonusAmount: number, sourceNode: Node) {
        this.spawnBonusMoneyCoins(bonusAmount, sourceNode);
    }

    public spawnPercentBonusCoins(basePrice: number, sourceNode: Node) {
        const bonusAmount = Math.floor(basePrice * (this.saleBonusPercent / 100));
        if (bonusAmount > 0) {
            this.spawnBonusMoneyCoins(bonusAmount, sourceNode);
        }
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

        this.selling = true;
        const category = ITEM_CATEGORY_TO_VALUE[this.acceptedCategory];
        const overlay = this.resolveSellBonusOverlay();
        if (!overlay) {
            this.selling = false;
            return;
        }

        void overlay.runSale(this, category).catch((error) => {
            console.error('[Huckster] Sale sequence failed:', error);
        }).finally(() => {
            this.selling = false;
        });
    }

    private resolveSellBonusOverlay(): SellBonusOverlay | null {
        if (this.sellBonusOverlay?.isValid) {
            return this.sellBonusOverlay;
        }

        this.sellBonusOverlay = this.node.scene?.getComponentInChildren(SellBonusOverlay) ?? null;
        if (this.sellBonusOverlay) {
            return this.sellBonusOverlay;
        }

        console.warn('[Huckster] SellBonusOverlay not found in scene.');
        return null;
    }

    private spawnBonusMoneyCoins(bonusAmount: number, sourceNode: Node) {
        if (!this.moneyCoinPrefab || !sourceNode?.isValid) {
            return;
        }

        const placeholders = this.resolveBonusPlaceholders();
        if (placeholders.length === 0) {
            console.warn('[Huckster] Bonus drop skipped: no MoneyPlaceHolder nodes found.');
            return;
        }

        const coinCount = Math.max(
            1,
            Math.min(this.maxBonusCoins, placeholders.length, bonusAmount),
        );
        const amounts = this.splitAmount(bonusAmount, coinCount);
        const targets = this.pickRandomPlaceholders(amounts.length, placeholders);

        for (let index = 0; index < amounts.length; index += 1) {
            this.spawnBonusCoin(sourceNode, targets[index], amounts[index]);
        }
    }

    private spawnBonusCoin(sourceNode: Node, placeholder: Node, amount: number) {
        if (!placeholder?.isValid || amount <= 0 || !this.moneyCoinPrefab) {
            return;
        }

        const coinRoot = instantiate(this.moneyCoinPrefab);
        prepareMoneyPrefabForSpawn(coinRoot);

        const container = this.node.parent ?? this.node;
        coinRoot.setParent(container);
        coinRoot.walk((child) => {
            child.layer = container.layer;
        });
        coinRoot.setSiblingIndex(container.children.length - 1);
        coinRoot.setWorldPosition(sourceNode.getWorldPosition());

        const coin = this.resolveCoinComponent(coinRoot);
        coin?.configureMoneyDrop(amount);
        this.setCoinPickupEnabled(coinRoot, false);
        activateSpawnedMoneyNode(coinRoot);

        const targetPos = placeholder.getWorldPosition(new Vec3());
        tween(coinRoot)
            .to(this.bonusDropFlyDuration, { worldPosition: targetPos }, { easing: 'sineOut' })
            .call(() => {
                if (coinRoot.isValid) {
                    this.setCoinPickupEnabled(coinRoot, true);
                }
            })
            .start();
    }

    private refreshBonusPlaceholders() {
        const assigned = this.bonusDropPlaceholders.filter((node) => node?.isValid);
        if (assigned.length > 0) {
            this.bonusDropPlaceholders = assigned;
            return;
        }

        this.bonusDropPlaceholders = this.findMoneyPlaceholderNodes();
    }

    private resolveBonusPlaceholders() {
        const assigned = this.bonusDropPlaceholders.filter((node) => node?.isValid);
        if (assigned.length > 0) {
            return assigned;
        }

        return this.findMoneyPlaceholderNodes();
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

    private pickRandomPlaceholders(count: number, placeholders: readonly Node[]) {
        const shuffled = [...placeholders].sort(() => Math.random() - 0.5);
        return shuffled.slice(0, count);
    }

    private splitAmount(total: number, count: number) {
        if (total <= 0 || count <= 0) {
            return [];
        }

        const baseAmount = Math.floor(total / count);
        const remainder = total - baseAmount * count;
        const amounts = Array.from({ length: count }, () => baseAmount);
        amounts[amounts.length - 1] += remainder;
        return amounts.filter((amount) => amount > 0);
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
