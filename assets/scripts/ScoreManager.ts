import { _decorator, Component, Label, Node, Prefab, Vec3, Collider2D, RigidBody2D, instantiate, tween } from 'cc';
import { Coin } from './Coin';
import { activateSpawnedMoneyNode, prepareMoneyPrefabForSpawn } from './MoneySpawnUtils';
const { ccclass, property } = _decorator;

@ccclass('ScoreManager')
export class ScoreManager extends Component {
    public static instance: ScoreManager | null = null;

    @property(Label)
    scoreLabel: Label | null = null;

    private score: number = 0;

    onLoad() {
        if (ScoreManager.instance && ScoreManager.instance !== this) {
            this.destroy();
            return;
        }

        ScoreManager.instance = this;
    }

    onDestroy() {
        if (ScoreManager.instance === this) {
            ScoreManager.instance = null;
        }
    }

    addScore(amount: number) {
        this.score += amount;

        if (this.scoreLabel) {
            this.scoreLabel.string = '₽: ' + this.score;
        }
    }

    collectCoin(coinNode: Node, amount: number = 500) {
        this.addScore(amount);
        this.flyCoinToScore(coinNode, 0.25);
    }

    public playSalePayoutFrom(
        sourceNode: Node,
        amount: number,
        visualPrefab: Prefab | null,
        duration = 0.35,
        onComplete?: () => void,
    ) {
        if (amount <= 0) {
            onComplete?.();
            return;
        }

        const visualNode = this.createMoneyVisual(sourceNode, visualPrefab);
        if (!visualNode) {
            this.addScore(amount);
            onComplete?.();
            return;
        }

        this.flyMoneyNodeToScore(visualNode, amount, duration, onComplete);
    }

    private createMoneyVisual(sourceNode: Node, visualPrefab: Prefab | null) {
        if (!sourceNode?.isValid) {
            return null;
        }

        const visualNode = visualPrefab
            ? instantiate(visualPrefab)
            : new Node('SalePayoutVisual');

        prepareMoneyPrefabForSpawn(visualNode, { removePhysics: true });

        const coin = visualNode.getComponent(Coin) ?? visualNode.getComponentInChildren(Coin);
        coin?.configureMoneyDrop(1);

        visualNode.setParent(sourceNode.parent ?? sourceNode);
        visualNode.setWorldPosition(sourceNode.getWorldPosition());
        visualNode.walk((child) => {
            child.layer = sourceNode.layer;
        });
        activateSpawnedMoneyNode(visualNode);

        return visualNode;
    }

    private flyCoinToScore(coinNode: Node, duration: number) {
        this.flyMoneyNodeToScore(coinNode, 0, duration);
    }

    private flyMoneyNodeToScore(
        coinNode: Node,
        amount: number,
        duration: number,
        onComplete?: () => void,
    ) {
        if (!this.scoreLabel?.node || !coinNode?.isValid) {
            if (amount > 0) {
                this.addScore(amount);
            }
            coinNode?.destroy();
            onComplete?.();
            return;
        }

        const targetWorldPos = this.scoreLabel.node.getWorldPosition(new Vec3());

        for (const collider of coinNode.getComponentsInChildren(Collider2D)) {
            collider.enabled = false;
        }

        for (const rigidBody of coinNode.getComponentsInChildren(RigidBody2D)) {
            rigidBody.enabled = false;
        }

        tween(coinNode)
            .parallel(
                tween().to(duration, { worldPosition: targetWorldPos }, { easing: 'sineOut' }),
                tween().to(duration, { scale: new Vec3(0.1, 0.1, 0.1) }, { easing: 'sineIn' }),
                tween().to(duration, { angle: 720 }, { easing: 'linear' }),
            )
            .call(() => {
                if (amount > 0) {
                    this.addScore(amount);
                }
                if (coinNode.isValid) {
                    coinNode.destroy();
                }
                onComplete?.();
            })
            .start();
    }
}
