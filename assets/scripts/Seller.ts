import {
    _decorator,
    Animation,
    CCFloat,
    Collider2D,
    Component,
    Contact2DType,
    Enum,
    IPhysics2DContact,
    Label,
    Node,
    Prefab,
    SpriteFrame,
    Vec3,
} from 'cc';
import { GameManager, JUMP_UPGRADE_MAX } from './GameManager';
import { ByeOverlay } from './ByeOverlay';
import { BribeOverlay } from './BribeOverlay';
import { LevelGenerator } from './LevelGenerator';
import { PoliceChaser } from './PoliceChaser';

const { ccclass, property } = _decorator;

const WATERMELON_GROUP = { name: 'Арбуз', id: 'watermelon', displayOrder: 1 };

export enum SellerProductOption {
    Watermelons,
    Seeds,
    Bags,
    Car,
}

export type SellerOfferKind = 'jump' | 'inventory' | 'watermelon' | 'car';

export const SELLER_PRODUCT_LABELS: Record<SellerProductOption, string> = {
    [SellerProductOption.Watermelons]: 'Арбузы',
    [SellerProductOption.Seeds]: 'Семечки',
    [SellerProductOption.Bags]: 'Сумки',
    [SellerProductOption.Car]: 'Автомобиль',
};

/** Оффер ещё можно купить когда-нибудь (деньги не учитываются). */
export function isSellerOfferAvailable(offer: SellerOfferKind): boolean {
    const manager = GameManager.getInstance();

    switch (offer) {
        case 'car':
            return !GameManager.carPurchased && (manager?.getCarPrice() ?? 0) > 0;
        case 'watermelon':
            return (manager?.getWatermelonPrice() ?? 0) > 0;
        case 'jump':
            return GameManager.getJumpUpgradeLevel() < JUMP_UPGRADE_MAX;
        case 'inventory':
            return GameManager.getInventoryUpgradeLevel() < (manager?.maxInventoryUpgradeLevel ?? 4);
        default:
            return false;
    }
}

export function resolveSellerOffer(product: SellerProductOption): SellerOfferKind {
    if (product === SellerProductOption.Bags) {
        return 'inventory';
    }

    if (product === SellerProductOption.Watermelons) {
        return 'watermelon';
    }

    if (product === SellerProductOption.Car) {
        return 'car';
    }

    return 'jump';
}

@ccclass('Seller')
export class Seller extends Component {
    @property({
        type: Enum(SellerProductOption),
        displayName: 'Accepted Category',
        tooltip: 'Тип товара продавца: арбузы — препятствие на дороге, семечки — прыжок, сумки — инвентарь, автомобиль — победа',
    })
    acceptedCategory = SellerProductOption.Watermelons;

    @property({
        type: Node,
        displayName: 'Buy Trigger',
        tooltip: 'Триггер покупки. Если не назначен, ищется дочерняя нода BuyTrigger.',
    })
    buyTrigger: Node | null = null;

    @property({
        type: Node,
        displayName: 'Seller Pers',
        tooltip: 'Персонаж продавца. Сюда летят деньги при покупке апгрейда.',
    })
    sellerPers: Node | null = null;

    @property({
        type: Label,
        displayName: 'Buy Amount Label',
        tooltip: 'Лейбл суммы покупки. Если не назначен, ищется дочерняя нода BuyAmountLabel.',
    })
    buyAmountLabel: Label | null = null;

    @property({
        type: Node,
        displayName: 'Buy Feedback Node',
        tooltip: 'Нода с лейблом и анимацией. Скрывается до покупки. Если не назначена — используется нода лейбла.',
    })
    buyFeedbackNode: Node | null = null;

    @property({
        type: Animation,
        displayName: 'Buy Feedback Animation',
        tooltip: 'Анимация при покупке. Если не назначена, ищется на Buy Feedback Node.',
    })
    buyFeedbackAnimation: Animation | null = null;

    @property({
        type: CCFloat,
        displayName: 'Buy Feedback Count Duration',
        tooltip: 'Сколько секунд длится анимация бегущих цифр при списании суммы покупки',
    })
    buyFeedbackCountDuration = 0.45;

    @property({
        type: SpriteFrame,
        displayName: 'Product Icon',
        tooltip: 'Иконка товара: летит по дуге от продавца к игроку',
    })
    productIcon: SpriteFrame | null = null;

    @property({
        type: CCFloat,
        displayName: 'Product Icon Fly Duration',
        tooltip: 'Сколько секунд иконка летит по дуге от продавца к игроку',
    })
    productIconFlyDuration = 0.35;

    @property({
        type: CCFloat,
        displayName: 'Product Icon Fly Arc Height',
        tooltip: 'Высота параболы над прямой между продавцом и игроком (в пикселях мира)',
    })
    productIconFlyArcHeight = 150;

    @property({
        type: CCFloat,
        displayName: 'Product Icon Width',
        tooltip: 'Ширина летящей иконки товара в пикселях UI',
    })
    productIconWidth = 148;

    @property({
        type: CCFloat,
        displayName: 'Product Icon Height',
        tooltip: 'Высота летящей иконки товара в пикселях UI',
    })
    productIconHeight = 166;

    @property({
        type: Prefab,
        group: WATERMELON_GROUP,
        displayName: 'Obstacle Prefab',
        tooltip: 'Префаб ObstacleWatermelon, который остаётся на дороге после покупки',
    })
    watermelonObstaclePrefab: Prefab | null = null;

    @property({
        type: CCFloat,
        group: WATERMELON_GROUP,
        displayName: 'Obstacle Lifetime',
        tooltip: 'Сколько секунд арбуз остаётся на дороге, после чего исчезает',
    })
    watermelonLifetime = 18;

    private triggerCollider: Collider2D | null = null;
    private interacting = false;
    private buyFeedbackDisplayedTotal = 0;
    private buyFeedbackSessionActive = false;
    private buyFeedbackCountFrameId = 0;

    onLoad() {
        if (!this.node?.isValid) {
            return;
        }

        if (!this.sellerPers) {
            this.sellerPers = this.node.getChildByName('SellerPers')
                ?? this.node.getChildByName('HucksterPers');
        }

        this.resolveBuyFeedbackReferences();
        this.hideBuyFeedback();
        this.refreshBuyAmountLabel();
    }

    onEnable() {
        this.bindTrigger();
        this.refreshBuyAmountLabel();
    }

    onDisable() {
        this.unbindTrigger();
    }

    onDestroy() {
        this.unbindTrigger();
        this.cancelBuyFeedbackCountTween();
        this.buyFeedbackAnimation?.off(Animation.EventType.FINISHED, this.onBuyFeedbackAnimationFinished, this);
    }

    public getProduct() {
        return this.acceptedCategory;
    }

    public getOfferKind() {
        return resolveSellerOffer(this.acceptedCategory);
    }

    public hasAvailableOffer() {
        return isSellerOfferAvailable(this.getOfferKind());
    }

    public canActivateBuyOverlay() {
        const manager = GameManager.getInstance();
        if (!manager) {
            return false;
        }

        return manager.canPurchaseOffer(this.getOfferKind());
    }

    public getPayoutSourceNode() {
        return this.sellerPers ?? this.node;
    }

    public getProductIcon() {
        return this.productIcon;
    }

    public getProductIconFlyDuration() {
        return Math.max(0.05, this.productIconFlyDuration);
    }

    public getProductIconFlyArcHeight() {
        return Math.max(0, this.productIconFlyArcHeight);
    }

    public getProductIconSize() {
        return {
            width: Math.max(1, this.productIconWidth),
            height: Math.max(1, this.productIconHeight),
        };
    }

    public spawnPurchasedWatermelonObstacle(spawnWorldPosition: Vec3) {
        if (this.getOfferKind() !== 'watermelon') {
            return;
        }

        if (!this.watermelonObstaclePrefab) {
            console.warn('[Seller] Watermelon Obstacle Prefab is not assigned.');
            return;
        }

        const obstacle = LevelGenerator.getInstance()?.spawnInGameplayChunk(
            this.watermelonObstaclePrefab,
            spawnWorldPosition,
            'ObstacleWatermelon',
        );
        if (!obstacle) {
            return;
        }

        this.bindWatermelonObstacle(obstacle);
    }

    public beginBuyFeedbackSession() {
        if (!this.node?.isValid) {
            return;
        }

        this.buyFeedbackSessionActive = true;
        this.buyFeedbackDisplayedTotal = 0;
        this.cancelBuyFeedbackCountTween();
        this.hideBuyFeedback();
    }

    public endBuyFeedbackSession() {
        this.buyFeedbackSessionActive = false;
        this.cancelBuyFeedbackCountTween();
        this.hideBuyFeedback();
        this.buyFeedbackDisplayedTotal = 0;
        this.refreshBuyAmountLabel();
    }

    public refreshBuyAmountLabel() {
        this.resolveBuyFeedbackReferences();
        if (!this.buyAmountLabel) {
            return;
        }

        const manager = GameManager.getInstance();
        if (!manager) {
            return;
        }

        const offer = this.getOfferKind();
        if (offer === 'car') {
            const price = manager.getCarPrice();
            this.buyAmountLabel.string = isSellerOfferAvailable('car') && price > 0 ? `${price}₽` : '';
            return;
        }

        if (offer === 'watermelon') {
            const price = manager.getWatermelonPrice();
            this.buyAmountLabel.string = isSellerOfferAvailable('watermelon') && price > 0 ? `${price}₽` : '';
            return;
        }

        if (!isSellerOfferAvailable(offer)) {
            this.buyAmountLabel.string = '';
            return;
        }

        const price = offer === 'jump'
            ? manager.getNextJumpUpgradePrice()
            : manager.getNextInventoryUpgradePrice();
        this.buyAmountLabel.string = `${price}₽`;
    }

    public addBuyFeedback(amount: number) {
        if (amount <= 0) {
            return Promise.resolve();
        }

        this.resolveBuyFeedbackReferences();

        const feedbackNode = this.buyFeedbackNode;
        if (!feedbackNode?.isValid) {
            return Promise.resolve();
        }

        feedbackNode.active = true;
        this.playBuyFeedbackAnimation();

        const from = this.buyFeedbackDisplayedTotal;
        const to = from + amount;
        this.buyFeedbackDisplayedTotal = to;

        return this.animateBuyFeedbackCount(from, to);
    }

    private bindTrigger() {
        this.unbindTrigger();

        if (!this.node?.isValid) {
            return;
        }

        const triggerNode = this.buyTrigger
            ?? this.node.getChildByName('BuyTrigger')
            ?? this.node.getChildByName('SellTrigger');
        this.triggerCollider = triggerNode?.getComponent(Collider2D) ?? null;
        this.triggerCollider?.on(Contact2DType.BEGIN_CONTACT, this.onBuyTriggerContact, this);
    }

    private unbindTrigger() {
        this.triggerCollider?.off(Contact2DType.BEGIN_CONTACT, this.onBuyTriggerContact, this);
        this.triggerCollider = null;
    }

    private onBuyTriggerContact(selfCollider: Collider2D, otherCollider: Collider2D, contact: IPhysics2DContact | null) {
        void selfCollider;
        void contact;

        if (this.interacting) return;
        if (otherCollider.node.name !== 'Player') return;
        if (BribeOverlay.isActive || GameManager.isGamePaused) return;
        if (!this.canActivateBuyOverlay()) return;

        const overlay = ByeOverlay.getInstance();
        if (!overlay) {
            console.warn('[Seller] OverlayBye not found in scene.');
            return;
        }

        this.interacting = true;
        void overlay.open(this).catch((error) => {
            console.error('[Seller] Overlay sequence failed:', error);
        }).finally(() => {
            this.interacting = false;
            if (this.node?.isValid) {
                this.refreshBuyAmountLabel();
            }
        });
    }

    private playBuyFeedbackAnimation() {
        const animation = this.buyFeedbackAnimation;
        if (!animation) {
            return;
        }

        animation.off(Animation.EventType.FINISHED, this.onBuyFeedbackAnimationFinished, this);
        animation.stop();
        animation.play();

        if (!this.buyFeedbackSessionActive) {
            animation.once(Animation.EventType.FINISHED, this.onBuyFeedbackAnimationFinished, this);
        }
    }

    private updateBuyFeedbackLabel(amount: number) {
        const label = this.resolveBuyFeedbackLabel();
        if (label) {
            label.string = `-${Math.max(0, Math.floor(amount))}₽`;
        }
    }

    private resolveBuyFeedbackLabel() {
        this.resolveBuyFeedbackReferences();

        if (this.buyFeedbackNode?.isValid) {
            return this.buyFeedbackNode.getComponent(Label)
                ?? this.buyFeedbackNode.getComponentInChildren(Label);
        }

        return this.buyAmountLabel;
    }

    private animateBuyFeedbackCount(from: number, to: number) {
        this.cancelBuyFeedbackCountTween();

        const duration = Math.max(0.05, this.buyFeedbackCountDuration);
        const startTimestamp = performance.now();

        return new Promise<void>((resolve) => {
            const step = () => {
                const elapsed = (performance.now() - startTimestamp) / 1000;
                const ratio = Math.min(1, elapsed / duration);
                const easedRatio = 1 - Math.cos((ratio * Math.PI) / 2);
                const value = from + (to - from) * easedRatio;
                this.updateBuyFeedbackLabel(value);

                if (ratio >= 1) {
                    this.updateBuyFeedbackLabel(to);
                    this.buyFeedbackCountFrameId = 0;
                    resolve();
                    return;
                }

                this.buyFeedbackCountFrameId = requestAnimationFrame(step);
            };

            this.buyFeedbackCountFrameId = requestAnimationFrame(step);
        });
    }

    private cancelBuyFeedbackCountTween() {
        if (this.buyFeedbackCountFrameId !== 0) {
            cancelAnimationFrame(this.buyFeedbackCountFrameId);
            this.buyFeedbackCountFrameId = 0;
        }
    }

    private resolveBuyFeedbackReferences() {
        if (!this.node?.isValid) {
            return;
        }

        if (!this.buyAmountLabel) {
            const labelNode = this.node.getChildByName('BuyAmountLabel')
                ?? this.node.getChildByName('SaleAmountLabel-001')
                ?? this.node.getChildByName('SaleAmountLabel');
            this.buyAmountLabel = labelNode?.getComponent(Label) ?? null;
        }

        if (!this.buyFeedbackNode) {
            this.buyFeedbackNode = this.node.getChildByName('SaleAmountLabel')
                ?? this.node.getChildByName('BuyFeedback')
                ?? null;
        }

        if (!this.buyFeedbackAnimation && this.buyFeedbackNode?.isValid) {
            this.buyFeedbackAnimation = this.buyFeedbackNode.getComponent(Animation)
                ?? this.buyFeedbackNode.getComponentInChildren(Animation);
        }
    }

    private hideBuyFeedback() {
        this.resolveBuyFeedbackReferences();
        if (this.buyFeedbackNode?.isValid) {
            this.buyFeedbackNode.active = false;
        }
    }

    private onBuyFeedbackAnimationFinished() {
        if (this.buyFeedbackSessionActive) {
            return;
        }

        this.hideBuyFeedback();
    }

    private bindWatermelonObstacle(obstacle: Node) {
        const collider = obstacle.getComponent(Collider2D);
        if (!collider) {
            return;
        }

        const onContact = (_selfCollider: Collider2D, otherCollider: Collider2D) => {
            PoliceChaser.applyWatermelonPenaltyTo(otherCollider.node);
        };

        collider.on(Contact2DType.BEGIN_CONTACT, onContact, this);

        if (this.watermelonLifetime <= 0) {
            return;
        }

        this.scheduleOnce(() => {
            collider.off(Contact2DType.BEGIN_CONTACT, onContact, this);
            if (obstacle.isValid) {
                obstacle.destroy();
            }
        }, this.watermelonLifetime);
    }
}

export function resolveSellerOfferFromPrefab(prefab: Prefab | null | undefined): SellerOfferKind | null {
    if (!prefab) {
        return null;
    }

    // Prefab-варианты (Seller_Watermelon и т.п.) часто хранят на prefab.data
    // значения SellerBase без property overrides — имя ассета надёжнее.
    const fromName = resolveSellerOfferFromName(prefab.name ?? '');
    if (fromName) {
        return fromName;
    }

    const root = prefab.data as Node | null | undefined;
    const seller = root?.getComponent?.(Seller)
        ?? root?.getComponentInChildren?.(Seller)
        ?? null;
    if (seller) {
        return seller.getOfferKind();
    }

    return null;
}

function resolveSellerOfferFromName(name: string): SellerOfferKind | null {
    const normalized = name.toLowerCase();
    if (normalized.includes('watermelon')) return 'watermelon';
    if (normalized.includes('car')) return 'car';
    if (normalized.includes('bag')) return 'inventory';
    if (normalized.includes('seed')) return 'jump';
    return null;
}
