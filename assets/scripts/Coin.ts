import { _decorator, Component, Collider2D, Contact2DType, Enum, IPhysics2DContact } from 'cc';
import { ScoreManager } from './ScoreManager';
import { InventoryStore } from './InventoryStore';
import { ItemDatabase, ItemCategory, ItemKind, ItemRecord } from './ItemDatabase';
import {
    ITEM_CATEGORY_TO_VALUE,
    ITEM_KIND_TO_VALUE,
    ITEM_VALUE_TO_VALUE,
    ItemCategoryOption,
    ItemKindOption,
    ItemValueOption,
    PRODUCT_ITEM_ID_TO_CATEGORY,
    PRODUCT_ITEM_ID_TO_VALUE,
    ProductItemIdOption,
} from './ItemInspectorOptions';

const { ccclass, property } = _decorator;

@ccclass('Coin')
export class Coin extends Component {
    @property({
        type: Enum(ItemKindOption),
        displayName: 'Item Kind',
        tooltip: 'Выберите: товар, деньги или бонус',
    })
    public itemKind = ItemKindOption.Product;

    @property({
        type: Enum(ProductItemIdOption),
        displayName: 'Item Id',
        tooltip: 'Выберите товар из списка',
        visible(this: Coin) {
            return this.itemKind === ItemKindOption.Product;
        },
    })
    public itemId = ProductItemIdOption.AudioCassette;

    @property({
        type: Enum(ItemCategoryOption),
        displayName: 'Category',
        tooltip: 'Категория товара',
        visible(this: Coin) {
            return this.itemKind === ItemKindOption.Product;
        },
    })
    public category = ItemCategoryOption.Tech;

    @property({
        type: Enum(ItemValueOption),
        displayName: 'Value',
        tooltip: 'Уровень цены из таблицы данных',
        visible(this: Coin) {
            return this.itemKind === ItemKindOption.Product;
        },
    })
    public value = ItemValueOption.Cheap;

    @property({
        displayName: 'Price',
        tooltip: 'Цена предмета',
        visible(this: Coin) {
            return this.itemKind === ItemKindOption.Product;
        },
    })
    public price = 0;

    @property({
        displayName: 'Money Amount',
        tooltip: 'Используется только для денег',
        visible(this: Coin) {
            return this.itemKind === ItemKindOption.Money;
        },
    })
    public moneyAmount = 500;

    private collected = false;

    onLoad() {
        if (this.getResolvedItemKind() === 'product') {
            this.syncFromDatabase();
        }

        const collider = this.getComponent(Collider2D);
        if (collider) {
            collider.on(Contact2DType.BEGIN_CONTACT, this.onContact, this);
        }
    }

    onValidate() {
        if (this.getResolvedItemKind() !== 'product') return;
        this.syncFromDatabase();
    }

    onContact(selfCollider: Collider2D, otherCollider: Collider2D, contact: IPhysics2DContact | null) {
        void selfCollider;
        void contact;

        if (this.collected) return;
        if (otherCollider.node.name !== 'Player') return;

        this.collected = true;

        const resolvedKind = this.getResolvedItemKind();
        if (resolvedKind === 'product') {
            this.collectProduct();
            return;
        }

        if (resolvedKind === 'bonus') {
            this.collectBonus();
            return;
        }

        this.collectMoney();
    }

    onDestroy() {
        const collider = this.getComponent(Collider2D);
        if (collider) {
            collider.off(Contact2DType.BEGIN_CONTACT, this.onContact, this);
        }
    }

    public applyItemFromDatabase(itemId: string, fallbackKind: ItemKind = 'product') {
        const resolvedItemId = this.findItemIdOptionByValue(itemId);
        if (resolvedItemId !== null) {
            this.itemId = resolvedItemId;
        }

        this.itemKind = this.findKindOptionByValue(fallbackKind);
        this.syncFromDatabase();
    }

    private syncFromDatabase() {
        const resolvedItem = this.resolveItemRecord();
        if (!resolvedItem) return;

        this.applyRecord(resolvedItem);
    }

    private resolveItemRecord(): ItemRecord | null {
        const itemId = this.getSelectedItemId();
        if (!itemId) return null;

        return ItemDatabase.getById(itemId);
    }

    private applyRecord(record: ItemRecord) {
        this.itemKind = this.findKindOptionByValue(record.kind);

        const resolvedItemId = this.findItemIdOptionByValue(record.id);
        if (resolvedItemId !== null) {
            this.itemId = resolvedItemId;
            this.category = PRODUCT_ITEM_ID_TO_CATEGORY[resolvedItemId];
        }

        this.value = this.findValueOptionByValue(record.value);
        this.price = record.price;
    }

    private collectProduct() {
        const record = this.resolveItemRecord();
        const item = (
            record
                ? {
                      ...record,
                      value: ITEM_VALUE_TO_VALUE[this.value],
                  }
                : {
                      id: this.getSelectedItemId() || this.node.name,
                      displayName: this.getSelectedItemId() || this.node.name,
                      kind: 'product' as ItemKind,
                      category: ITEM_CATEGORY_TO_VALUE[this.category],
                      value: ITEM_VALUE_TO_VALUE[this.value],
                      price: this.price,
                      iconPath: '',
                  }
        ) as ItemRecord;

        InventoryStore.addItem(item);
        this.node.destroy();
    }

    private collectMoney() {
        const amount = this.price > 0 ? this.price : this.moneyAmount;
        const manager = ScoreManager.instance;
        if (manager) {
            manager.collectCoin(this.node, amount);
            return;
        }

        this.node.destroy();
    }

    private collectBonus() {
        this.node.destroy();
    }

    private getResolvedItemKind(): ItemKind {
        return ITEM_KIND_TO_VALUE[this.itemKind];
    }

    private getSelectedItemId() {
        return PRODUCT_ITEM_ID_TO_VALUE[this.itemId];
    }

    private findKindOptionByValue(kind: ItemKind) {
        for (const key of Object.values(ItemKindOption)) {
            if (typeof key !== 'number') continue;
            if (ITEM_KIND_TO_VALUE[key as ItemKindOption] === kind) {
                return key as ItemKindOption;
            }
        }

        return ItemKindOption.Money;
    }

    private findItemIdOptionByValue(itemId: string) {
        for (const key of Object.values(ProductItemIdOption)) {
            if (typeof key !== 'number') continue;
            if (PRODUCT_ITEM_ID_TO_VALUE[key as ProductItemIdOption] === itemId) {
                return key as ProductItemIdOption;
            }
        }

        return null;
    }

    private findValueOptionByValue(value: string) {
        for (const key of Object.values(ItemValueOption)) {
            if (typeof key !== 'number') continue;
            if (ITEM_VALUE_TO_VALUE[key as ItemValueOption] === value) {
                return key as ItemValueOption;
            }
        }

        return ItemValueOption.Cheap;
    }
}
