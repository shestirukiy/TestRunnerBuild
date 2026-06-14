import { _decorator, Collider2D, Component, Contact2DType, Enum, IPhysics2DContact, Node } from 'cc';
import { InventoryPanel } from './InventoryPanel';
import { InventoryStore } from './InventoryStore';
import { ItemCategoryOption, ITEM_CATEGORY_TO_VALUE } from './ItemDatabase';
import { ScoreManager } from './ScoreManager';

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

    private triggerCollider: Collider2D | null = null;
    private selling = false;

    onEnable() {
        this.bindTrigger();
    }

    onDisable() {
        this.unbindTrigger();
    }

    onDestroy() {
        this.unbindTrigger();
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
        const sale = InventoryStore.sellByCategory(category);
        if (sale.totalCount <= 0) {
            this.selling = false;
            return;
        }

        ScoreManager.instance?.addScore(sale.totalPrice);
        InventoryPanel.getInstance()?.syncFromStore();
        this.scheduleOnce(() => {
            this.selling = false;
        }, 0.25);
    }
}
