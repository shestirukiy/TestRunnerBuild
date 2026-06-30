import {
    _decorator,
    Button,
    CCFloat,
    Component,
    find,
    input,
    Input,
    Label,
    Node,
    Sprite,
    SpriteFrame,
    UITransform,
    EventMouse,
    EventTouch,
    Vec3,
} from 'cc';
import { GameManager } from './GameManager';
import { GameTime } from './GameTime';
import { ScoreManager } from './ScoreManager';
import { SELLER_PRODUCT_LABELS, type Seller, type SellerOfferKind } from './Seller';

const { ccclass, property } = _decorator;

const OVERLAY_UI_GROUP = { name: 'Overlay UI', id: 'overlayUi', displayOrder: 0 };
const SELLER_PRESENTATION_GROUP = { name: 'Seller Presentation', id: 'sellerPresentation', displayOrder: 1 };
const BUY_SLOW_MO_GROUP = { name: 'Слоумо', id: 'buySlowMo', displayOrder: 2 };

@ccclass('ByeOverlay')
export class ByeOverlay extends Component {
    public static isActive = false;
    public static instance: ByeOverlay | null = null;

    public static getInstance(): ByeOverlay | null {
        if (ByeOverlay.instance?.isValid) {
            return ByeOverlay.instance;
        }

        const candidates = [
            find('Canvas/UILayer/OverlayBye'),
            find('Canvas/OverlayBye'),
            find('OverlayBye'),
        ];

        for (const candidate of candidates) {
            const overlay = candidate?.getComponent(ByeOverlay);
            if (overlay?.isValid && overlay.node?.isValid) {
                ByeOverlay.instance = overlay;
                return overlay;
            }
        }

        return null;
    }

    @property({ type: Label, group: OVERLAY_UI_GROUP, displayName: 'Title Label' })
    titleLabel: Label | null = null;

    @property({ type: Label, group: OVERLAY_UI_GROUP, displayName: 'Price Label' })
    priceLabel: Label | null = null;

    @property({ type: Label, group: OVERLAY_UI_GROUP, displayName: 'Status Label' })
    statusLabel: Label | null = null;

    @property({ type: Button, group: OVERLAY_UI_GROUP, displayName: 'Buy Button' })
    buyButton: Button | null = null;

    @property({ type: Node, group: OVERLAY_UI_GROUP, displayName: 'Tap Blocker' })
    tapBlocker: Node | null = null;

    @property({
        type: Node,
        group: SELLER_PRESENTATION_GROUP,
        displayName: 'Watermelon Seller Character',
        tooltip: 'Персонаж продавца арбузов в оверлее',
    })
    watermelonSellerCharacter: Node | null = null;

    @property({
        type: Node,
        group: SELLER_PRESENTATION_GROUP,
        displayName: 'Seed Seller Character',
        tooltip: 'Персонаж продавца семечек в оверлее',
    })
    seedSellerCharacter: Node | null = null;

    @property({
        type: Node,
        group: SELLER_PRESENTATION_GROUP,
        displayName: 'Bag Seller Character',
        tooltip: 'Персонаж продавца сумок в оверлее',
    })
    bagSellerCharacter: Node | null = null;

    @property({
        type: Node,
        group: SELLER_PRESENTATION_GROUP,
        displayName: 'Watermelon Product Icon',
        tooltip: 'Иконка товара для продавца арбузов',
    })
    watermelonProductIcon: Node | null = null;

    @property({
        type: Node,
        group: SELLER_PRESENTATION_GROUP,
        displayName: 'Seed Product Icon',
        tooltip: 'Иконка товара для продавца семечек',
    })
    seedProductIcon: Node | null = null;

    @property({
        type: Node,
        group: SELLER_PRESENTATION_GROUP,
        displayName: 'Bag Product Icon',
        tooltip: 'Иконка товара для продавца сумок',
    })
    bagProductIcon: Node | null = null;

    @property({
        type: Node,
        group: SELLER_PRESENTATION_GROUP,
        displayName: 'Car Seller Character',
        tooltip: 'Персонаж продавца автомобиля в оверлее',
    })
    carSellerCharacter: Node | null = null;

    @property({
        type: Node,
        group: SELLER_PRESENTATION_GROUP,
        displayName: 'Car Product Icon',
        tooltip: 'Иконка автомобиля в оверлее покупки',
    })
    carProductIcon: Node | null = null;

    @property({
        type: CCFloat,
        group: BUY_SLOW_MO_GROUP,
        displayName: 'Scale',
        tooltip: 'Скорость игры пока открыт оверлей покупки (0.35 = 35% от обычной)',
    })
    slowMoScale = 0.35;

    @property({
        type: CCFloat,
        group: BUY_SLOW_MO_GROUP,
        displayName: 'Ease In',
        tooltip: 'Плавный вход в слоумо при открытии оверлея (секунды реального времени)',
    })
    slowMoEaseIn = 0.3;

    @property({
        type: CCFloat,
        group: BUY_SLOW_MO_GROUP,
        displayName: 'Ease Out',
        tooltip: 'Плавный выход из слоумо при закрытии оверлея (секунды реального времени)',
    })
    slowMoEaseOut = 0.35;

    private activeSeller: Seller | null = null;
    private closeResolve: (() => void) | null = null;
    private purchasing = false;
    private timeScaleFrameId = 0;
    private timeScaleTweenResolve: (() => void) | null = null;
    private buySessionId = 0;
    private flyingProductIcon: Node | null = null;
    private purchaseFeedbackPausedGame = false;
    private controlledOverlayDisable = false;

    public static abortIfActive() {
        ByeOverlay.getInstance()?.abortBuySession();
    }

    public abortBuySession() {
        this.buySessionId++;
        this.cancelTimeScaleTween();
        this.destroyFlyingProductIcon();
        this.resumeGameAfterPurchaseFeedback();
        GameManager.getPlayer()?.cancelPurchaseFeedbackAnimation();
        GameTime.reset();
        GameManager.getPlayer()?.clearSpeedPenaltyState();
        this.finishClose();
        this.activeSeller?.endBuyFeedbackSession();
        this.activeSeller = null;
        this.purchasing = false;
        this.resetSellerPresentation();
        this.setOverlayNodeActive(false);
    }

    onLoad() {
        ByeOverlay.instance = this;
        this.setOverlayNodeActive(false);
        this.resolveReferences();
        this.resetSellerPresentation();
        this.bindBuyButton();
    }

    onDestroy() {
        if (ByeOverlay.instance === this) {
            ByeOverlay.instance = null;
        }
    }

    onEnable() {
        input.on(Input.EventType.TOUCH_START, this.onBackdropTap, this);
        input.on(Input.EventType.MOUSE_DOWN, this.onBackdropTap, this);
    }

    onDisable() {
        input.off(Input.EventType.TOUCH_START, this.onBackdropTap, this);
        input.off(Input.EventType.MOUSE_DOWN, this.onBackdropTap, this);

        if (this.controlledOverlayDisable) {
            this.cancelTimeScaleTween();
            if (!ByeOverlay.isActive) {
                GameTime.reset();
            }
            return;
        }

        if (ByeOverlay.isActive) {
            this.abortBuySession();
            return;
        }

        this.cancelTimeScaleTween();
        GameTime.reset();
    }

    public async open(seller: Seller) {
        if (ByeOverlay.isActive) {
            return;
        }

        if (!seller?.isValid || !seller.node?.isValid) {
            return;
        }

        if (!seller.canActivateBuyOverlay()) {
            return;
        }

        const sessionId = ++this.buySessionId;
        ByeOverlay.isActive = true;
        this.activeSeller = seller;
        this.purchasing = false;

        try {
            if (!this.node?.isValid) {
                throw new Error('[ByeOverlay] Overlay node is missing.');
            }

            seller.beginBuyFeedbackSession();
            GameManager.getPlayer()?.clearSpeedPenaltyState();
            this.resolveReferences();
            this.syncOverlayPresentation();
            this.node.setPosition(0, 0, 0);
            this.showOverlayUi();
            this.applySellerPresentation(seller.getOfferKind());
            this.refreshOfferView(seller);

            await this.easeTimeScaleUnscaled(this.slowMoScale, this.slowMoEaseIn);

            if (!this.isBuySessionActive(sessionId)) {
                return;
            }

            await new Promise<void>((resolve) => {
                this.closeResolve = resolve;
            });
        } catch (error) {
            console.error('[ByeOverlay] Overlay sequence failed:', error);
            this.cancelTimeScaleTween();
            GameTime.reset();
        } finally {
            if (sessionId !== this.buySessionId) {
                return;
            }

            this.resetSellerPresentation();

            try {
                await this.easeTimeScaleUnscaled(1, this.slowMoEaseOut);
            } catch (error) {
                console.error('[ByeOverlay] Failed to restore time scale:', error);
            }

            if (sessionId !== this.buySessionId) {
                return;
            }

            this.cancelTimeScaleTween();
            GameTime.reset();
            GameManager.getPlayer()?.clearSpeedPenaltyState();
            this.closeResolve = null;
            this.activeSeller?.endBuyFeedbackSession();
            this.activeSeller = null;
            this.resetSellerPresentation();
            this.setOverlayNodeActive(false);
        }
    }

    private isBuySessionActive(sessionId: number) {
        return sessionId === this.buySessionId && this.isValid;
    }

    private async onBuyPressed() {
        if (this.purchasing || !this.activeSeller?.isValid) {
            return;
        }

        const seller = this.activeSeller;
        const sessionId = this.buySessionId;
        const offer = seller.getOfferKind();
        const manager = GameManager.getInstance();
        if (!manager) {
            return;
        }

        if (!this.canBuyOffer(manager, offer)) {
            return;
        }

        const price = this.getOfferPrice(manager, offer);
        this.purchasing = true;
        this.setBuyButtonEnabled(false);
        this.hideOverlayUi();

        try {
            const purchased = offer === 'car'
                ? manager.tryBuyCar()
                : offer === 'watermelon'
                    ? manager.tryBuyWatermelon()
                    : offer === 'jump'
                        ? manager.tryBuyJumpUpgrade()
                        : manager.tryBuyInventoryUpgrade();

            if (!purchased) {
                this.showOverlayUi();
                this.refreshOfferView(seller);
                return;
            }

            await this.runPurchaseFeedbackSequence(seller, price, sessionId);

            if (!this.isBuySessionActive(sessionId)) {
                return;
            }

            if (offer === 'car') {
                GameManager.getPlayer()?.triggerGameWin();
                return;
            }

            if (offer === 'watermelon') {
                const player = GameManager.getPlayer();
                const spawnPosition = player?.isValid
                    ? player.node.getWorldPosition(new Vec3())
                    : seller.node.getWorldPosition(new Vec3());
                seller.spawnPurchasedWatermelonObstacle(spawnPosition);
            }

            this.finishClose();
        } finally {
            this.purchasing = false;
        }
    }

    private async runPurchaseFeedbackSequence(seller: Seller, price: number, sessionId: number) {
        await ScoreManager.instance?.playPurchasePaymentToAsync(
            seller.getPayoutSourceNode(),
            price,
        );

        if (!this.isBuySessionActive(sessionId)) {
            return;
        }

        await seller.addBuyFeedback(price);

        if (!this.isBuySessionActive(sessionId)) {
            return;
        }

        await this.flyProductIconToPlayer(seller, sessionId);

        if (!this.isBuySessionActive(sessionId)) {
            return;
        }

        this.pauseGameForPurchaseFeedback();
        GameTime.scale = 1;
        GameTime.syncAnimationsUnder(find('Canvas'));

        try {
            const player = GameManager.getPlayer();
            await player?.playPurchaseFeedbackAnimation();
        } finally {
            this.resumeGameAfterPurchaseFeedback();
        }
    }

    private pauseGameForPurchaseFeedback() {
        if (this.purchaseFeedbackPausedGame) {
            return;
        }

        this.purchaseFeedbackPausedGame = true;
        GameManager.isGamePaused = true;
    }

    private resumeGameAfterPurchaseFeedback() {
        if (!this.purchaseFeedbackPausedGame) {
            return;
        }

        this.purchaseFeedbackPausedGame = false;
        GameManager.isGamePaused = false;
    }

    private async flyProductIconToPlayer(seller: Seller, sessionId: number) {
        const spriteFrame = seller.getProductIcon();
        const player = GameManager.getPlayer();
        const overlayIconNode = this.getProductIconNode(seller.getOfferKind());
        const sourceNode = overlayIconNode?.isValid
            ? overlayIconNode
            : seller.getPayoutSourceNode();

        if (!spriteFrame || !player?.isValid || !sourceNode?.isValid) {
            return;
        }

        if (overlayIconNode?.isValid) {
            overlayIconNode.active = false;
        }

        const layer = this.resolveIconFlyLayer();
        const iconNode = this.createProductIconNode(spriteFrame, layer, sourceNode, seller);
        this.flyingProductIcon = iconNode;

        const legDuration = seller.getProductIconFlyDuration();
        const arcHeight = seller.getProductIconFlyArcHeight();

        await this.flyIconAlongParabola(
            iconNode,
            sessionId,
            () => sourceNode.getWorldPosition(new Vec3()),
            () => player.node.getWorldPosition(new Vec3()),
            legDuration,
            arcHeight,
        );

        this.destroyFlyingProductIcon();
    }

    private flyIconAlongParabola(
        iconNode: Node,
        sessionId: number,
        getStartPos: () => Vec3,
        getEndPos: () => Vec3,
        durationSeconds: number,
        arcHeight: number,
    ) {
        const startPos = getStartPos().clone();

        return new Promise<void>((resolve) => {
            const startTime = performance.now();

            const step = () => {
                if (!this.isBuySessionActive(sessionId) || !iconNode.isValid) {
                    resolve();
                    return;
                }

                const elapsed = (performance.now() - startTime) / 1000;
                const ratio = Math.min(1, elapsed / durationSeconds);
                const easedRatio = 1 - Math.cos((ratio * Math.PI) / 2);
                const endPos = getEndPos();
                const nextPos = this.computeParabolicPosition(startPos, endPos, easedRatio, arcHeight);
                iconNode.setWorldPosition(nextPos);

                if (ratio >= 1) {
                    iconNode.setWorldPosition(endPos);
                    resolve();
                    return;
                }

                requestAnimationFrame(step);
            };

            requestAnimationFrame(step);
        });
    }

    private computeParabolicPosition(start: Vec3, end: Vec3, t: number, arcHeight: number) {
        const pos = new Vec3();
        Vec3.lerp(pos, start, end, t);
        pos.y += 4 * arcHeight * t * (1 - t);
        return pos;
    }

    private createProductIconNode(spriteFrame: SpriteFrame, layer: Node, sourceNode: Node, seller: Seller) {
        const iconNode = new Node('PurchaseProductIcon');
        iconNode.setParent(layer);

        const sprite = iconNode.addComponent(Sprite);
        sprite.spriteFrame = spriteFrame;

        const iconTransform = iconNode.getComponent(UITransform) ?? iconNode.addComponent(UITransform);
        const iconSize = seller.getProductIconSize();
        iconTransform.setContentSize(iconSize.width, iconSize.height);

        iconNode.setWorldPosition(sourceNode.getWorldPosition(new Vec3()));
        iconNode.layer = layer.layer;
        return iconNode;
    }

    private destroyFlyingProductIcon() {
        if (this.flyingProductIcon?.isValid) {
            this.flyingProductIcon.destroy();
        }

        this.flyingProductIcon = null;
    }

    private resolveIconFlyLayer() {
        return find('Canvas') ?? this.node.parent ?? this.node;
    }

    private hideOverlayUi() {
        this.resetSellerPresentation();

        for (const child of this.node.children) {
            child.active = false;
        }
    }

    private showOverlayUi() {
        if (!this.node?.isValid) {
            return;
        }

        this.setOverlayNodeActive(true);

        for (const child of this.node.children) {
            child.active = true;
        }
    }

    private setOverlayNodeActive(active: boolean) {
        if (!this.node?.isValid) {
            if (!active) {
                ByeOverlay.isActive = false;
            }
            return;
        }

        if (!active) {
            this.controlledOverlayDisable = true;
            ByeOverlay.isActive = false;
            this.node.active = false;
            this.controlledOverlayDisable = false;
            return;
        }

        this.node.active = true;
    }

    private onBackdropTap(event: EventTouch | EventMouse) {
        if (!this.node.activeInHierarchy || this.purchasing) {
            return;
        }

        const target = event.target as Node | null;
        if (this.buyButton?.node?.isValid && target && this.isDescendantOf(target, this.buyButton.node)) {
            return;
        }

        this.finishClose();
    }

    private finishClose() {
        if (!this.closeResolve) {
            return;
        }

        this.resetSellerPresentation();

        const resolve = this.closeResolve;
        this.closeResolve = null;
        resolve();
    }

    private refreshOfferView(seller: Seller) {
        const manager = GameManager.getInstance();
        const offer = seller.getOfferKind();
        const productLabel = SELLER_PRODUCT_LABELS[seller.getProduct()];
        const price = manager ? this.getOfferPrice(manager, offer) : 0;
        const level = offer === 'jump'
            ? GameManager.getJumpUpgradeLevel()
            : offer === 'inventory'
                ? GameManager.getInventoryUpgradeLevel()
                : offer === 'watermelon'
                    ? GameManager.getWatermelonPurchaseLevel()
                    : 0;

        if (this.titleLabel) {
            this.titleLabel.string = productLabel;
        }

        if (this.priceLabel) {
            this.priceLabel.string = `${price}₽`;
        }

        if (this.statusLabel) {
            if (offer === 'car') {
                this.statusLabel.string = 'Побег от ментов';
            } else if (offer === 'watermelon') {
                this.statusLabel.string = `Арбуз: ${level} → ${level + 1}`;
            } else {
                const offerTitle = offer === 'jump' ? 'Прыжок' : 'Инвентарь';
                this.statusLabel.string = `${offerTitle}: ур. ${level} → ${level + 1}`;
            }
        }

        this.setBuyButtonEnabled(!this.purchasing);
    }

    private canBuyOffer(manager: GameManager, offer: SellerOfferKind) {
        return manager.canPurchaseOffer(offer);
    }

    private getOfferPrice(manager: GameManager, offer: SellerOfferKind) {
        if (offer === 'car') {
            return manager.getCarPrice();
        }

        if (offer === 'watermelon') {
            return manager.getWatermelonPrice();
        }

        return offer === 'jump'
            ? manager.getNextJumpUpgradePrice()
            : manager.getNextInventoryUpgradePrice();
    }

    private setBuyButtonEnabled(enabled: boolean) {
        if (this.buyButton) {
            this.buyButton.interactable = enabled;
        }
    }

    private bindBuyButton() {
        if (!this.buyButton?.node?.isValid) {
            return;
        }

        // Copied BlackButtn prefabs may still have LinkButton.openLink in clickEvents.
        this.buyButton.clickEvents.length = 0;

        this.buyButton.node.off(Button.EventType.CLICK, this.onBuyPressed, this);
        this.buyButton.node.on(Button.EventType.CLICK, this.onBuyPressed, this);
    }

    private resolveReferences() {
        if (!this.node?.isValid) {
            return;
        }

        if (!this.titleLabel) {
            this.titleLabel = this.node.getChildByName('Title')?.getComponent(Label)
                ?? this.findLabelByName('Title');
        }

        if (!this.priceLabel) {
            this.priceLabel = this.node.getChildByName('Price')?.getComponent(Label)
                ?? this.node.getChildByPath('ShopPriceBar/Price')?.getComponent(Label)
                ?? this.node.getChildByPath('Overlay/Price')?.getComponent(Label)
                ?? this.findLabelByName('Price');
        }

        if (!this.statusLabel) {
            this.statusLabel = this.node.getChildByName('Status')?.getComponent(Label)
                ?? this.findLabelByName('Status');
        }

        if (!this.buyButton) {
            this.buyButton = this.node.getChildByName('BuyButton')?.getComponent(Button)
                ?? this.node.getComponentInChildren(Button);
        }

        if (!this.tapBlocker) {
            this.tapBlocker = this.node.getChildByName('TapBlocker') ?? this.node;
        }

        if (!this.watermelonSellerCharacter) {
            this.watermelonSellerCharacter = this.node.getChildByName('WatermelonSellerChar');
        }

        if (!this.seedSellerCharacter) {
            this.seedSellerCharacter = this.node.getChildByName('SeedSellerChar');
        }

        if (!this.bagSellerCharacter) {
            this.bagSellerCharacter = this.node.getChildByName('BagSellerChar');
        }

        if (!this.watermelonProductIcon) {
            this.watermelonProductIcon = this.node.getChildByName('WatermelonProductIcon');
        }

        if (!this.seedProductIcon) {
            this.seedProductIcon = this.node.getChildByName('SeedProductIcon');
        }

        if (!this.bagProductIcon) {
            this.bagProductIcon = this.node.getChildByName('BagProductIcon');
        }

        if (!this.carSellerCharacter) {
            this.carSellerCharacter = this.node.getChildByName('CarSellerChar');
        }

        if (!this.carProductIcon) {
            this.carProductIcon = this.node.getChildByName('IconCar')
                ?? this.node.getChildByName('CarProductIcon');
        }

        this.bindBuyButton();
    }

    private getSellerPresentationEntries() {
        return [
            {
                offer: 'watermelon' as SellerOfferKind,
                character: this.watermelonSellerCharacter,
                icon: this.watermelonProductIcon,
            },
            {
                offer: 'jump' as SellerOfferKind,
                character: this.seedSellerCharacter,
                icon: this.seedProductIcon,
            },
            {
                offer: 'inventory' as SellerOfferKind,
                character: this.bagSellerCharacter,
                icon: this.bagProductIcon,
            },
            {
                offer: 'car' as SellerOfferKind,
                character: this.carSellerCharacter,
                icon: this.carProductIcon,
            },
        ];
    }

    private getSellerPresentationNodes() {
        const nodes: Node[] = [];

        for (const entry of this.getSellerPresentationEntries()) {
            if (entry.character?.isValid) {
                nodes.push(entry.character);
            }

            if (entry.icon?.isValid) {
                nodes.push(entry.icon);
            }
        }

        return nodes;
    }

    private getProductIconNode(offer: SellerOfferKind) {
        if (offer === 'watermelon') {
            return this.watermelonProductIcon;
        }

        if (offer === 'car') {
            return this.carProductIcon;
        }

        if (offer === 'jump') {
            return this.seedProductIcon;
        }

        return this.bagProductIcon;
    }

    private resetSellerPresentation() {
        for (const node of this.getSellerPresentationNodes()) {
            node.active = false;
        }
    }

    private applySellerPresentation(offer: SellerOfferKind) {
        for (const entry of this.getSellerPresentationEntries()) {
            const isActive = entry.offer === offer;

            if (entry.character?.isValid) {
                entry.character.active = isActive;
            }

            if (entry.icon?.isValid) {
                entry.icon.active = isActive;
            }
        }
    }

    private syncOverlayPresentation() {
        const overlayLayer = this.node.layer;

        this.node.walk((child) => {
            child.layer = overlayLayer;
        });

        const buttonNode = this.buyButton?.node;
        if (!buttonNode?.isValid) {
            return;
        }

        const buttonPos = buttonNode.position;
        buttonNode.setPosition(buttonPos.x, buttonPos.y, 0);

        for (const child of buttonNode.children) {
            const childPos = child.position;
            child.setPosition(childPos.x, childPos.y, 0);
        }
    }

    private findLabelByName(name: string) {
        if (!this.node?.isValid) {
            return null;
        }

        for (const label of this.node.getComponentsInChildren(Label)) {
            if (label.node.name === name) {
                return label;
            }
        }

        return null;
    }

    private isDescendantOf(node: Node, ancestor: Node) {
        let current: Node | null = node;
        while (current) {
            if (current === ancestor) {
                return true;
            }

            current = current.parent;
        }

        return false;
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
}
