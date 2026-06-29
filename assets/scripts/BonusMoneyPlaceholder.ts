import { _decorator, Color, Component, Node, Sprite } from 'cc';

const { ccclass, property } = _decorator;

const OCCUPIED_TINT = new Color(140, 140, 140, 255);

@ccclass('BonusMoneyPlaceholder')
export class BonusMoneyPlaceholder extends Component {
    @property({
        type: Node,
        displayName: 'Free Visual',
        tooltip: 'Нода, видимая когда слот свободен. Если пусто — ищется дочерняя Free.',
    })
    freeVisual: Node | null = null;

    @property({
        type: Node,
        displayName: 'Occupied Visual',
        tooltip: 'Нода, видимая когда слот занят. Если пусто — ищется дочерняя Occupied.',
    })
    occupiedVisual: Node | null = null;

    private sprite: Sprite | null = null;
    private freeSpriteColor: Color | null = null;
    private reserved = false;
    private occupiedCoin: Node | null = null;

    public get isOccupied() {
        return this.reserved || (this.occupiedCoin?.isValid ?? false);
    }

    onLoad() {
        this.sprite = this.getComponent(Sprite);
        if (this.sprite) {
            this.freeSpriteColor = this.sprite.color.clone();
        }

        if (!this.freeVisual) {
            this.freeVisual = this.node.getChildByName('Free');
        }

        if (!this.occupiedVisual) {
            this.occupiedVisual = this.node.getChildByName('Occupied');
        }

        this.syncVisual();
    }

    onDestroy() {
        this.detachCoinListener();
    }

    /** Резервирует слот до прилёта монеты. */
    public reserve() {
        if (this.isOccupied) {
            return false;
        }

        this.reserved = true;
        this.syncVisual();
        return true;
    }

    public occupy(coin: Node | null) {
        this.reserved = false;
        this.detachCoinListener();

        if (!coin?.isValid) {
            this.release();
            return;
        }

        this.occupiedCoin = coin;
        this.syncVisual();
        coin.once(Node.EventType.NODE_DESTROYED, this.release, this);
    }

    public release() {
        this.reserved = false;
        this.detachCoinListener();
        this.occupiedCoin = null;
        this.syncVisual();
    }

    private detachCoinListener() {
        if (this.occupiedCoin?.isValid) {
            this.occupiedCoin.off(Node.EventType.NODE_DESTROYED, this.release, this);
        }
    }

    private syncVisual() {
        const occupied = this.isOccupied;

        if (this.freeVisual?.isValid) {
            this.freeVisual.active = !occupied;
        }

        if (this.occupiedVisual?.isValid) {
            this.occupiedVisual.active = occupied;
        }

        if (this.sprite && this.freeSpriteColor) {
            this.sprite.color = occupied
                ? OCCUPIED_TINT
                : this.freeSpriteColor;
        }
    }
}
