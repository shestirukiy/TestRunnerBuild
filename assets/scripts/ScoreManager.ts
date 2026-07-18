import {
    _decorator,
    Component,
    Label,
    Node,
    Vec3,
} from 'cc';
import { activateSpawnedMoneyNode, captureNodeWorldScale, prepareMoneyPrefabForSpawn, restoreNodeWorldScale } from './MoneySpawnUtils';
import { MoneyFlyToScoreboard } from './MoneyFlyToScoreboard';

const { ccclass, property } = _decorator;

@ccclass('ScoreManager')
export class ScoreManager extends Component {
    public static instance: ScoreManager | null = null;

    @property(Label)
    scoreLabel: Label | null = null;

    @property({ type: MoneyFlyToScoreboard, displayName: 'Money Fly' })
    moneyFly: MoneyFlyToScoreboard | null = null;

    private score: number = 0;
    private displayedScore: number = 0;

    onLoad() {
        ScoreManager.instance = this;
    }

    onDestroy() {
        if (ScoreManager.instance === this) {
            ScoreManager.instance = null;
        }
    }

    /** Реальный баланс + сразу обновляет табло. */
    addScore(amount: number) {
        const delta = Math.floor(amount);
        if (delta === 0) {
            return;
        }

        this.score += delta;
        this.displayedScore += delta;
        this.refreshScoreLabel();
    }

    /** Реальный баланс сразу, табло позже через revealScore. */
    public creditScore(amount: number) {
        const delta = Math.floor(amount);
        if (delta === 0) {
            return;
        }

        this.score += delta;
    }

    /** Показать на табло сумму, которая уже долетела иконками. */
    public revealScore(amount: number) {
        const delta = Math.max(0, Math.floor(amount));
        if (delta === 0) {
            return;
        }

        this.displayedScore = Math.min(this.score, this.displayedScore + delta);
        this.refreshScoreLabel();
    }

    public getScore() {
        return this.score;
    }

    public getDisplayedScore() {
        return this.displayedScore;
    }

    public setScore(amount: number) {
        this.score = Math.max(0, Math.floor(amount));
        this.displayedScore = this.score;
        this.refreshScoreLabel();
    }

    public canAfford(amount: number) {
        return amount <= 0 || this.score >= amount;
    }

    public spend(amount: number) {
        const price = Math.max(0, Math.floor(amount));
        if (price > 0 && this.score < price) {
            return false;
        }

        this.score -= price;
        this.displayedScore = this.score;
        this.refreshScoreLabel();
        return true;
    }

    private refreshScoreLabel() {
        if (this.scoreLabel) {
            this.scoreLabel.string = '₽: ' + this.displayedScore;
        }
    }

    collectCoin(coinNode: Node, amount: number = 500) {
        const fly = this.resolveMoneyFly();
        if (!fly || !coinNode?.isValid) {
            this.addScore(amount);
            coinNode?.destroy();
            return;
        }

        const pickupNode = coinNode;
        const pos = pickupNode.getWorldPosition(new Vec3());
        const worldScale = captureNodeWorldScale(pickupNode);

        prepareMoneyPrefabForSpawn(pickupNode, { removePhysics: true });
        pickupNode.setParent(fly.node, true);
        pickupNode.setWorldPosition(pos);
        restoreNodeWorldScale(pickupNode, worldScale);
        pickupNode.walk((child) => {
            child.layer = fly.node.layer;
        });
        activateSpawnedMoneyNode(pickupNode);

        void fly.flyGameplayVisual(pickupNode, () => this.addScore(amount));
    }

    public playSalePayoutFrom(
        sourceNode: Node,
        amount: number,
        onComplete?: () => void,
    ) {
        if (amount <= 0) {
            onComplete?.();
            return;
        }

        this.creditScore(amount);
        this.playSalePayoutVisualFrom(sourceNode, amount, onComplete);
    }

    public playSalePayoutVisualFrom(
        sourceNode: Node,
        amount: number,
        onComplete?: () => void,
    ) {
        if (amount <= 0) {
            onComplete?.();
            return;
        }

        const fly = this.resolveMoneyFly();
        if (!fly || !sourceNode?.isValid) {
            this.revealScore(amount);
            onComplete?.();
            return;
        }

        void fly.flySalePayout(
            sourceNode,
            amount,
            onComplete,
            (pieceAmount) => this.revealScore(pieceAmount),
        );
    }

    public playSalePayoutFromAsync(
        sourceNode: Node,
        amount: number,
    ) {
        return new Promise<void>((resolve) => {
            this.playSalePayoutFrom(sourceNode, amount, resolve);
        });
    }

    public playSalePayoutVisualFromAsync(
        sourceNode: Node,
        amount: number,
    ) {
        return new Promise<void>((resolve) => {
            this.playSalePayoutVisualFrom(sourceNode, amount, resolve);
        });
    }

    public playPurchasePaymentToAsync(targetNode: Node, amount: number) {
        const fly = this.resolveMoneyFly();
        if (!fly || !targetNode?.isValid || amount <= 0) {
            return Promise.resolve();
        }

        return fly.flyPurchasePayment(targetNode, amount);
    }

    private resolveMoneyFly() {
        if (this.moneyFly?.isValid) {
            return this.moneyFly;
        }

        const resolved = this.getComponent(MoneyFlyToScoreboard);
        if (resolved?.isValid) {
            this.moneyFly = resolved;
            if (!resolved.scoreLabel) {
                resolved.scoreLabel = this.scoreLabel;
            }
            return resolved;
        }

        return null;
    }
}
