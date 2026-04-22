import { _decorator, Component, Label, Node, Vec3, Collider2D, tween } from 'cc';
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
        this.flyCoinToScore(coinNode);
    }

    private flyCoinToScore(coinNode: Node) {
        if (!this.scoreLabel?.node || !coinNode || !coinNode.isValid) {
            coinNode?.destroy();
            return;
        }

        const targetWorldPos = this.scoreLabel.node.getWorldPosition(new Vec3());

        const collider = coinNode.getComponent(Collider2D);
        if (collider) {
            collider.enabled = false;
        }

        tween(coinNode)
            .parallel(
                tween().to(0.25, { worldPosition: targetWorldPos }, { easing: 'sineOut' }),
                tween().to(0.25, { scale: new Vec3(0.1, 0.1, 0.1) }, { easing: 'sineIn' }),
                tween().to(0.25, { angle: 720 }, { easing: 'linear' }),
            )
            .call(() => {
                if (coinNode.isValid) {
                    coinNode.destroy();
                }
            })
            .start();
    }
}
