import {
    _decorator,
    Button,
    Component,
    EventMouse,
    EventTouch,
    find,
    input,
    Input,
    Label,
    Node,
    UITransform,
} from 'cc';
import { GameManager } from './GameManager';
import { GameTime } from './GameTime';
import { PoliceChaser } from './PoliceChaser';
import { ScoreManager } from './ScoreManager';

const { ccclass, property } = _decorator;

const OVERLAY_UI_GROUP = { name: 'Overlay UI', id: 'bribeOverlayUi', displayOrder: 0 };
const PRESENTATION_GROUP = { name: 'Police Presentation', id: 'bribePresentation', displayOrder: 1 };

@ccclass('BribeOverlay')
export class BribeOverlay extends Component {
    public static isActive = false;
    public static instance: BribeOverlay | null = null;

    public static getInstance(): BribeOverlay | null {
        if (BribeOverlay.instance?.isValid) {
            return BribeOverlay.instance;
        }

        const candidates = [
            find('Canvas/UILayer/OverlayBribe'),
            find('Canvas/OverlayBribe'),
            find('OverlayBribe'),
        ];

        for (const candidate of candidates) {
            const overlay = candidate?.getComponent(BribeOverlay);
            if (overlay?.isValid && overlay.node?.isValid) {
                BribeOverlay.instance = overlay;
                return overlay;
            }
        }

        return null;
    }

    public static abortIfActive() {
        BribeOverlay.getInstance()?.abortSession();
    }

    /** Поимка ментом: нет денег → GO, иначе оверлей взятки. */
    public static async handlePoliceCatch(playerNode: Node | null) {
        if (BribeOverlay.isActive) {
            return;
        }

        const manager = GameManager.getInstance();
        const player = GameManager.getPlayer();
        if (!manager || !player || !GameManager.gameStarted) {
            return;
        }

        if (!manager.canPayBribe()) {
            player.triggerGameOver();
            return;
        }

        let overlay = BribeOverlay.getInstance();
        if (!overlay) {
            overlay = BribeOverlay.ensureRuntimeOverlay();
        }

        if (!overlay) {
            console.warn('[BribeOverlay] OverlayBribe not found — game over fallback.');
            player.triggerGameOver();
            return;
        }

        await overlay.open(playerNode);
    }

    @property({ type: Label, group: OVERLAY_UI_GROUP, displayName: 'Price Label' })
    priceLabel: Label | null = null;

    @property({ type: Button, group: OVERLAY_UI_GROUP, displayName: 'Pay Button' })
    payButton: Button | null = null;

    @property({
        type: Node,
        group: PRESENTATION_GROUP,
        displayName: 'Police Character',
        tooltip: 'Персонаж мента в оверлее (на будущее: анимация пересчёта купюр)',
    })
    policeCharacter: Node | null = null;

    @property({
        type: Node,
        group: PRESENTATION_GROUP,
        displayName: 'Bribe Icon',
        tooltip: 'Иконка взятки / купюр',
    })
    bribeIcon: Node | null = null;

    private closeResolve: (() => void) | null = null;
    private paying = false;
    private sessionId = 0;
    private controlledOverlayDisable = false;
    private paidThisSession = false;
    private pausedGameForOverlay = false;

    onLoad() {
        BribeOverlay.instance = this;
        this.setOverlayNodeActive(false);
        this.bindPayButton();
    }

    onDestroy() {
        if (BribeOverlay.instance === this) {
            BribeOverlay.instance = null;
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
            return;
        }

        if (BribeOverlay.isActive) {
            this.abortSession();
            return;
        }

        this.resumeGameAfterOverlay();
        GameTime.reset();
    }

    public abortSession() {
        this.sessionId++;
        this.resumeGameAfterOverlay();
        GameTime.reset();
        GameManager.getPlayer()?.clearSpeedPenaltyState();
        this.finishClose();
        this.paying = false;
        this.paidThisSession = false;
        this.setOverlayNodeActive(false);
    }

    public async open(_playerNode: Node | null) {
        if (BribeOverlay.isActive) {
            return;
        }

        const sessionId = ++this.sessionId;
        BribeOverlay.isActive = true;
        this.paying = false;
        this.paidThisSession = false;

        try {
            if (!this.node?.isValid) {
                throw new Error('[BribeOverlay] Overlay node is missing.');
            }

            // Полная пауза: иначе в слоумо можно добежать до продавца и добрать деньги на взятку.
            this.pauseGameForOverlay();
            GameManager.getPlayer()?.clearSpeedPenaltyState();
            this.bindPayButton();
            this.node.setPosition(0, 0, 0);
            this.showOverlayUi();
            this.refreshView();

            if (!this.isSessionActive(sessionId)) {
                return;
            }

            await new Promise<void>((resolve) => {
                this.closeResolve = resolve;
            });
        } catch (error) {
            console.error('[BribeOverlay] Sequence failed:', error);
            this.resumeGameAfterOverlay();
            GameTime.reset();
            if (!this.paidThisSession) {
                GameManager.getPlayer()?.triggerGameOver();
            }
        } finally {
            if (sessionId !== this.sessionId) {
                return;
            }

            this.resumeGameAfterOverlay();
            GameTime.reset();
            GameManager.getPlayer()?.clearSpeedPenaltyState();
            this.closeResolve = null;
            this.setOverlayNodeActive(false);

            if (!this.paidThisSession) {
                GameManager.getPlayer()?.triggerGameOver();
            }
        }
    }

    private isSessionActive(sessionId: number) {
        return sessionId === this.sessionId && this.isValid;
    }

    private async onPayPressed() {
        if (this.paying || !BribeOverlay.isActive) {
            return;
        }

        const manager = GameManager.getInstance();
        if (!manager) {
            return;
        }

        const sessionId = this.sessionId;
        const price = manager.getNextBribePrice();
        this.paying = true;
        this.setPayButtonEnabled(false);

        try {
            if (!manager.canPayBribe() || !manager.tryPayBribe()) {
                this.paidThisSession = false;
                this.finishClose();
                return;
            }

            manager.confiscateAllInventory();
            this.paidThisSession = true;

            await ScoreManager.instance?.playPurchasePaymentToAsync(
                this.bribeIcon?.isValid ? this.bribeIcon : this.node,
                price,
            );

            if (!this.isSessionActive(sessionId)) {
                return;
            }

            PoliceChaser.notifyBribePaid();
            this.finishClose();
        } finally {
            this.paying = false;
        }
    }

    private refreshView() {
        const manager = GameManager.getInstance();
        const price = manager?.getNextBribePrice() ?? 0;

        if (this.priceLabel) {
            this.priceLabel.string = `${price}₽`;
        }

        this.setPayButtonEnabled(manager?.canPayBribe() === true);
    }

    private bindPayButton() {
        if (!this.payButton) {
            return;
        }

        this.payButton.node.off(Button.EventType.CLICK, this.onPayPressed, this);
        this.payButton.node.on(Button.EventType.CLICK, this.onPayPressed, this);
    }

    private setPayButtonEnabled(enabled: boolean) {
        if (this.payButton) {
            this.payButton.interactable = enabled;
        }
    }

    private onBackdropTap(event: EventTouch | EventMouse) {
        if (!this.node.activeInHierarchy || this.paying) {
            return;
        }

        const target = event.target as Node | null;
        if (this.payButton?.node?.isValid && target && this.isDescendantOf(target, this.payButton.node)) {
            return;
        }

        // Закрыть без оплаты = проигрыш (finally).
        this.finishClose();
    }

    private finishClose() {
        if (!this.closeResolve) {
            return;
        }

        const resolve = this.closeResolve;
        this.closeResolve = null;
        resolve();
    }

    private showOverlayUi() {
        this.setOverlayNodeActive(true);
        for (const child of this.node.children) {
            child.active = true;
        }
    }

    private setOverlayNodeActive(active: boolean) {
        if (!this.node?.isValid) {
            if (!active) {
                BribeOverlay.isActive = false;
            }
            return;
        }

        if (!active) {
            this.controlledOverlayDisable = true;
            BribeOverlay.isActive = false;
            this.node.active = false;
            this.controlledOverlayDisable = false;
            return;
        }

        this.node.active = true;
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

    private pauseGameForOverlay() {
        if (this.pausedGameForOverlay) {
            return;
        }

        this.pausedGameForOverlay = true;
        GameManager.isGamePaused = true;
        GameTime.reset();
    }

    private resumeGameAfterOverlay() {
        if (!this.pausedGameForOverlay) {
            return;
        }

        this.pausedGameForOverlay = false;
        GameManager.isGamePaused = false;
        GameTime.reset();
    }

    /** Минимальный оверлей, если в сцене ещё нет OverlayBribe (удобно для первого теста). */
    private static ensureRuntimeOverlay(): BribeOverlay | null {
        const layer = find('Canvas/UILayer') ?? find('Canvas');
        if (!layer) {
            return null;
        }

        const existing = layer.getChildByName('OverlayBribe');
        if (existing) {
            return existing.getComponent(BribeOverlay) ?? existing.addComponent(BribeOverlay);
        }

        const root = new Node('OverlayBribe');
        root.setParent(layer);
        root.addComponent(UITransform).setContentSize(1920, 1080);
        root.setPosition(0, 0, 0);

        const price = BribeOverlay.createLabelChild(root, 'Price', '0₽', 0, 80);
        const payNode = new Node('PayButton');
        payNode.setParent(root);
        payNode.setPosition(0, -120, 0);
        payNode.addComponent(UITransform).setContentSize(280, 80);
        const payLabel = BribeOverlay.createLabelChild(payNode, 'Label', 'Заплатить', 0, 0);
        payLabel.fontSize = 36;
        const button = payNode.addComponent(Button);

        const overlay = root.addComponent(BribeOverlay);
        overlay.priceLabel = price;
        overlay.payButton = button;
        BribeOverlay.instance = overlay;
        return overlay;
    }

    private static createLabelChild(parent: Node, name: string, text: string, x: number, y: number) {
        const node = new Node(name);
        node.setParent(parent);
        node.setPosition(x, y, 0);
        node.addComponent(UITransform).setContentSize(600, 80);
        const label = node.addComponent(Label);
        label.string = text;
        label.fontSize = 42;
        label.horizontalAlign = Label.HorizontalAlign.CENTER;
        label.verticalAlign = Label.VerticalAlign.CENTER;
        return label;
    }
}
