import { _decorator, Component, Collider2D, Contact2DType, IPhysics2DContact } from 'cc';
import { ScoreManager } from './ScoreManager';
const { ccclass } = _decorator;

@ccclass('Coin')
export class Coin extends Component {
    private collected = false;

    onLoad() {
        const collider = this.getComponent(Collider2D);
        if (collider) {
            collider.on(Contact2DType.BEGIN_CONTACT, this.onContact, this);
        }
    }

    onContact(selfCollider: Collider2D, otherCollider: Collider2D, contact: IPhysics2DContact | null) {
        void selfCollider;
        void contact;

        if (this.collected) return;
        if (otherCollider.node.name !== 'Player') return;

        this.collected = true;

        const manager = ScoreManager.instance;
        if (manager) {
            manager.collectCoin(this.node, 500);
            return;
        }

        this.node.destroy();
    }

    onDestroy() {
        const collider = this.getComponent(Collider2D);
        if (collider) {
            collider.off(Contact2DType.BEGIN_CONTACT, this.onContact, this);
        }
    }
}
