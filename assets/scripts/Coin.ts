import { _decorator, Component, Collider2D, Contact2DType, Enum, IPhysics2DContact, Sprite, SpriteFrame, assetManager } from 'cc';
import { ScoreManager } from './ScoreManager';
import { InventoryStore } from './InventoryStore';
import { InventoryPanel } from './InventoryPanel';
import { ItemDatabase, ItemRecord, ItemKindOption, ProductItemIdOption, PRODUCT_ITEM_ID_TO_VALUE } from './ItemDatabase';

const { ccclass, property } = _decorator;

@ccclass('Coin')
export class Coin extends Component {
    @property({
        type: Enum(ItemKindOption),
        displayName: 'Item Kind',
        tooltip: 'Тип предмета: item, money или bonus',
    })
    public itemKind = ItemKindOption.Item;

    @property({
        type: Enum(ProductItemIdOption),
        displayName: 'Item Id',
        tooltip: 'Выберите item из списка',
        visible: function (this: Coin) {
            return this.itemKind === ItemKindOption.Item;
        },
    })
    public itemId = ProductItemIdOption.AudioCassette;

    private collected = false;
    private sprite: Sprite | null = null;
    private activeIconUuid: string | null = null;

    onLoad() {
        this.sprite = this.getComponent(Sprite);

        const collider = this.getComponent(Collider2D);
        if (collider) {
            collider.on(Contact2DType.BEGIN_CONTACT, this.onContact, this);
        }
    }

    start() {
        this.syncFromDatabase();
    }

    onValidate() {
        this.syncFromDatabase();
    }

    onContact(selfCollider: Collider2D, otherCollider: Collider2D, contact: IPhysics2DContact | null) {
        void selfCollider;
        void contact;

        if (this.collected) return;
        if (otherCollider.node.name !== 'Player') return;

        this.collected = true;
        this.collectProduct();
    }

    onDestroy() {
        const collider = this.getComponent(Collider2D);
        if (collider) {
            collider.off(Contact2DType.BEGIN_CONTACT, this.onContact, this);
        }
    }

    public applyItemFromDatabase(itemId: string) {
        const resolvedItemId = this.findItemIdOptionByValue(itemId);
        if (resolvedItemId !== null) {
            this.itemId = resolvedItemId;
        }

        this.syncFromDatabase();
    }

    private syncFromDatabase() {
        const record = this.resolveItemRecord();
        if (!record) return;

        this.itemId = this.findItemIdOptionByValue(record.id) ?? this.itemId;
        void this.updateSpriteFromRecord(record);
    }

    private resolveItemRecord(): ItemRecord | null {
        const itemId = this.getSelectedItemId();
        if (!itemId) return null;

        return ItemDatabase.getById(itemId);
    }

    private collectProduct() {
        const record = this.resolveItemRecord();
        if (!record) {
            this.node.destroy();
            return;
        }

        if (this.itemKind === ItemKindOption.Money) {
            if (ScoreManager.instance) {
                ScoreManager.instance.collectCoin(this.node, record.price);
            } else {
                this.node.destroy();
            }
            return;
        }

        const inventoryPanel = InventoryPanel.getInstance();
        if (inventoryPanel) {
            const collected = inventoryPanel.collectItem(this.node, record);
            if (collected) {
                return;
            }

            console.warn(`[Coin] Inventory is full for item "${record.id}"`);
            this.node.destroy();
            return;
        }

        InventoryStore.addItem(record);
        this.node.destroy();
    }

    private async updateSpriteFromRecord(record: ItemRecord) {
        const sprite = this.sprite ?? this.getComponent(Sprite);
        if (!sprite) return;

        const iconUuid = record.iconUuid.trim();
        if (!iconUuid) return;

        if (this.activeIconUuid === iconUuid && sprite.spriteFrame) {
            return;
        }

        const spriteFrame = await this.loadSpriteFrame(iconUuid);
        if (!spriteFrame || !this.isValid) return;

        const currentRecord = this.resolveItemRecord();
        if (!currentRecord) return;

        const currentIconUuid = currentRecord.iconUuid.trim();
        if (currentIconUuid !== iconUuid) return;

        this.activeIconUuid = iconUuid;
        sprite.spriteFrame = spriteFrame;
    }

    private loadSpriteFrame(iconUuid: string): Promise<SpriteFrame | null> {
        return new Promise((resolve) => {
            assetManager.loadAny({ uuid: iconUuid, type: SpriteFrame }, (error, spriteFrame) => {
                if (error || !spriteFrame) {
                    console.warn(`[Coin] SpriteFrame not found for UUID "${iconUuid}"`, error);
                    resolve(null);
                    return;
                }

                resolve(spriteFrame);
            });
        });
    }

    private getSelectedItemId() {
        return PRODUCT_ITEM_ID_TO_VALUE[this.itemId];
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
}
