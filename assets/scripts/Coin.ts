import { _decorator, Component, Collider2D, Contact2DType, Enum, IPhysics2DContact, Sprite, SpriteFrame, assetManager } from 'cc';
import { ScoreManager } from './ScoreManager';
import { InventoryStore } from './InventoryStore';
import { InventoryPanel } from './inventory/InventoryPanel';
import { ItemDatabase, ItemRecord, CollectibleKindOption, ProductItemIdOption, PRODUCT_ITEM_ID_TO_VALUE } from './ItemDatabase';
import { GameManager } from './GameManager';
import { IconOutlineCopies } from './IconOutlineCopies';

const { ccclass, property } = _decorator;
const MONEY_ICON_UUID = '119e754c-14be-4944-8c40-4ad26a8b5d76@f9941';

@ccclass('Coin')
export class Coin extends Component {
    @property({
        type: Enum(CollectibleKindOption),
        displayName: 'Collectible Kind',
        tooltip: 'Тип подбираемого объекта: item, money или bonus',
    })
    public collectibleKind = CollectibleKindOption.Item;

    @property({
        type: Enum(ProductItemIdOption),
        displayName: 'Item Id',
        tooltip: 'Выберите item из списка',
        visible: function (this: Coin) {
            return this.collectibleKind === CollectibleKindOption.Item;
        },
    })
    public itemId = ProductItemIdOption.AudioCassette;

    @property({
        displayName: 'Заменить на случайный',
        tooltip: 'При появлении заменить item на случайный из базы с учётом весов ценности',
        visible: function (this: Coin) {
            return this.collectibleKind === CollectibleKindOption.Item;
        },
    })
    public replaceWithRandom = false;

    private collected = false;
    private randomItemApplied = false;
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
        this.applyRandomItemIfNeeded();
        this.syncFromDatabase();
    }

    onValidate() {
        if (!this.replaceWithRandom) {
            this.syncFromDatabase();
        }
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

    private applyRandomItemIfNeeded() {
        if (this.randomItemApplied) return;
        if (this.collectibleKind !== CollectibleKindOption.Item) return;
        if (!this.replaceWithRandom) return;

        this.randomItemApplied = true;
        const currentItemId = this.getSelectedItemId();
        const randomRecord = ItemDatabase.pickRandomItem(currentItemId ?? undefined);
        if (!randomRecord) return;

        this.itemId = this.findItemIdOptionByValue(randomRecord.id) ?? this.itemId;
    }

    private syncFromDatabase() {
        if (this.collectibleKind !== CollectibleKindOption.Item) {
            this.setOutlineEnabled(false);

            if (this.collectibleKind === CollectibleKindOption.Money) {
                void this.updateSpriteFromIconUuid(MONEY_ICON_UUID);
                return;
            }

            const nonItemRecord = this.resolveItemRecord();
            if (nonItemRecord) {
                void this.updateSpriteFromRecord(nonItemRecord);
            }
            return;
        }

        const record = this.resolveItemRecord();
        if (!record) return;

        this.itemId = this.findItemIdOptionByValue(record.id) ?? this.itemId;
        this.applyOutlineColor(record);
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

        if (this.collectibleKind === CollectibleKindOption.Money) {
            if (ScoreManager.instance) {
                ScoreManager.instance.collectCoin(this.node, record.price);
            } else {
                this.node.destroy();
            }
            return;
        }

        const inventoryPanel = InventoryPanel.getInstance();
        if (inventoryPanel) {
            const collected = inventoryPanel.collectItem(this.node, record, () => {
                GameManager.getPlayer()?.triggerSpeedPenaltyDamage();
            });
            if (collected) {
                return;
            }

            console.warn(`[Coin] Inventory is full for item "${record.id}"`);
            GameManager.getPlayer()?.triggerSpeedPenaltyDamage();
            this.node.destroy();
            return;
        }

        InventoryStore.addItem(record);
        this.node.destroy();
    }

    private async updateSpriteFromRecord(record: ItemRecord) {
        await this.updateSpriteFromIconUuid(record.iconUuid);
    }

    private async updateSpriteFromIconUuid(iconUuid: string) {
        const sprite = this.sprite ?? this.getComponent(Sprite);
        if (!sprite) return;

        const normalizedIconUuid = iconUuid.trim();
        if (!normalizedIconUuid) return;

        if (this.activeIconUuid === normalizedIconUuid && sprite.spriteFrame) {
            this.refreshOutline();
            return;
        }

        const spriteFrame = await this.loadSpriteFrame(normalizedIconUuid);
        if (!spriteFrame || !this.isValid) return;

        if (this.resolveCurrentIconUuid() !== normalizedIconUuid) return;

        this.activeIconUuid = normalizedIconUuid;
        sprite.spriteFrame = spriteFrame;
        this.refreshOutline();
    }

    private refreshOutline() {
        const outline = this.getComponent(IconOutlineCopies);
        outline?.refreshOutline();
        this.scheduleOnce(() => outline?.refreshOutline(), 0);
    }

    private applyOutlineColor(record: ItemRecord) {
        const outline = this.getComponent(IconOutlineCopies);
        if (!outline) return;

        this.setOutlineEnabled(true);
        outline.outlineColor = ItemDatabase.getOutlineColorByValue(record.value);
    }

    private resolveCurrentIconUuid() {
        if (this.collectibleKind === CollectibleKindOption.Money) {
            return MONEY_ICON_UUID;
        }

        return this.resolveItemRecord()?.iconUuid.trim() ?? null;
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

    private setOutlineEnabled(enabled: boolean) {
        const outline = this.getComponent(IconOutlineCopies);
        if (!outline) return;

        outline.enabledOutline = enabled;
        outline.refreshOutline();
        this.scheduleOnce(() => outline.refreshOutline(), 0);
    }
}
