import { _decorator, CCInteger, Component, Collider2D, Contact2DType, Enum, IPhysics2DContact, Node, Sprite, SpriteFrame, Vec3, assetManager } from 'cc';
import { ScoreManager } from './ScoreManager';
import { InventoryStore } from './InventoryStore';
import { InventoryPanel } from './inventory/InventoryPanel';
import { ItemDatabase, ItemRecord, CollectibleKindOption, ProductItemIdOption, PRODUCT_ITEM_ID_TO_VALUE, type ItemValue } from './ItemDatabase';
import './LootPicker';
import { GameManager } from './GameManager';
import { IconOutlineCopies } from './IconOutlineCopies';
import { LevelGenerator } from './LevelGenerator';
import { MoneyFlyToScoreboard } from './MoneyFlyToScoreboard';
import { PoliceChaser } from './PoliceChaser';
import { applySpritePreservingSize } from './MoneySpawnUtils';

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

    @property({
        type: CCInteger,
        displayName: 'Custom Money Amount',
        tooltip: 'Сумма для money-предмета. Если 0, берётся price из базы по Item Id.',
        visible: function (this: Coin) {
            return this.collectibleKind === CollectibleKindOption.Money;
        },
    })
    public customMoneyAmount = 0;

    private collected = false;
    private randomItemApplied = false;
    private moneySpriteLocked = false;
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
        // Высота после первого кадра — чанк уже в дереве, LevelGenerator точно доступен.
        this.scheduleOnce(() => {
            if (this.collectibleKind === CollectibleKindOption.Money && !this.moneySpriteLocked) {
                this.syncFromDatabase();
            }
            this.applyLootHeightFromCurrentItem();
        }, 0);
    }

    onValidate() {
        if (this.collectibleKind === CollectibleKindOption.Money) {
            this.moneySpriteLocked = false;
            this.syncFromDatabase();
            return;
        }

        if (!this.replaceWithRandom) {
            this.syncFromDatabase();
        }
    }

    onContact(selfCollider: Collider2D, otherCollider: Collider2D, contact: IPhysics2DContact | null) {
        void selfCollider;
        void contact;

        if (this.collected) return;
        if (!this.isPlayerCollider(otherCollider)) return;

        this.collected = true;
        this.collectProduct();
    }

    private isPlayerCollider(otherCollider: Collider2D) {
        let node: Node | null = otherCollider.node;
        while (node) {
            if (node.name === 'Player') {
                return true;
            }
            node = node.parent;
        }

        return false;
    }

    onDestroy() {
        const collider = this.getComponent(Collider2D);
        if (collider) {
            collider.off(Contact2DType.BEGIN_CONTACT, this.onContact, this);
        }
    }

    public configureMoneyDrop(amount: number) {
        const sprite = MoneyFlyToScoreboard.resolveSpriteForAmount(amount);
        this.configureMoneyVisual(amount, sprite);
    }

    public configureMoneyVisual(amount: number, spriteFrame: SpriteFrame | null) {
        this.collectibleKind = CollectibleKindOption.Money;
        this.customMoneyAmount = Math.max(0, Math.floor(amount));
        this.collected = false;
        this.setOutlineEnabled(false);

        const resolvedSprite = spriteFrame ?? MoneyFlyToScoreboard.resolveSpriteForAmount(this.customMoneyAmount);
        if (resolvedSprite) {
            const sprite = this.sprite ?? this.getComponent(Sprite);
            if (sprite) {
                this.moneySpriteLocked = true;
                this.activeIconUuid = null;
                applySpritePreservingSize(sprite, resolvedSprite);
                this.refreshOutline();
            }
            return;
        }

        this.moneySpriteLocked = false;
        this.syncFromDatabase();
    }

    public getMoneyAmount() {
        if (this.customMoneyAmount > 0) {
            return this.customMoneyAmount;
        }

        return this.resolveItemRecord()?.price ?? 0;
    }

    private getMoneyPickupNode() {
        if (this.node.parent?.name === 'Money') {
            return this.node.parent;
        }

        return this.node;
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
        this.applyLootHeightForValue(randomRecord.value);
    }

    private applyLootHeightFromCurrentItem() {
        if (this.collectibleKind !== CollectibleKindOption.Item) return;
        if (!this.replaceWithRandom) return;

        const record = this.resolveItemRecord();
        if (!record) return;

        this.applyLootHeightForValue(record.value);
    }

    private applyLootHeightForValue(value: ItemValue) {
        const worldY = LevelGenerator.getInstance()?.getLootWorldYForValue(value);
        if (worldY === null || worldY === undefined || !Number.isFinite(worldY)) {
            return;
        }

        const parent = this.node.parent;
        if (parent?.isValid) {
            const world = this.node.worldPosition;
            const targetWorld = new Vec3(world.x, worldY, world.z);
            const local = new Vec3();
            parent.inverseTransformPoint(local, targetWorld);
            this.node.setPosition(local);
            return;
        }

        const world = this.node.worldPosition;
        this.node.setWorldPosition(world.x, worldY, world.z);
    }

    private syncFromDatabase() {
        if (this.collectibleKind !== CollectibleKindOption.Item) {
            this.setOutlineEnabled(false);

            if (this.collectibleKind === CollectibleKindOption.Money) {
                if (this.moneySpriteLocked) {
                    return;
                }

                const amount = this.getMoneyAmount();
                const denominationSprite = MoneyFlyToScoreboard.resolveSpriteForAmount(amount);
                if (denominationSprite) {
                    const sprite = this.sprite ?? this.getComponent(Sprite);
                    if (sprite) {
                        applySpritePreservingSize(sprite, denominationSprite);
                        this.activeIconUuid = null;
                        this.refreshOutline();
                    }
                    return;
                }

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
        if (this.collectibleKind === CollectibleKindOption.Money) {
            const amount = this.getMoneyAmount();
            if (amount <= 0) {
                this.node.destroy();
                return;
            }

            if (ScoreManager.instance) {
                ScoreManager.instance.collectCoin(this.getMoneyPickupNode(), amount);
            } else {
                this.getMoneyPickupNode().destroy();
            }
            return;
        }

        const record = this.resolveItemRecord();
        if (!record) {
            this.node.destroy();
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
        PoliceChaser.notifyTheftCommitted();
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
