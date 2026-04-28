import { _decorator, Component, Collider2D, Contact2DType, Enum, IPhysics2DContact } from 'cc';
import { ScoreManager } from './ScoreManager';
import { InventoryStore } from './InventoryStore';
import { ItemDatabase, ItemCategory, ItemKind, ItemRecord, ItemValue } from './ItemDatabase';

const { ccclass, property } = _decorator;

export enum ItemKindOption {
    Product,
    Money,
    Bonus,
}

const ITEM_KIND_TO_VALUE: Record<ItemKindOption, ItemKind> = {
    [ItemKindOption.Product]: 'product',
    [ItemKindOption.Money]: 'money',
    [ItemKindOption.Bonus]: 'bonus',
};

export enum ItemCategoryOption {
    Tech,
    Clothing,
    Food,
    Media,
    Jewelry,
}

const ITEM_CATEGORY_TO_VALUE: Record<ItemCategoryOption, ItemCategory> = {
    [ItemCategoryOption.Tech]: 'tech',
    [ItemCategoryOption.Clothing]: 'clothing',
    [ItemCategoryOption.Food]: 'food',
    [ItemCategoryOption.Media]: 'media',
    [ItemCategoryOption.Jewelry]: 'jewelry',
};

export const ItemValueOption = {
    Cheap: 0,
    Normal: 1,
    Expensive: 2,
    Rare: 3,
    Luxury: 4,
    Dangerous: 5,
} as const;

export type ItemValueOption = (typeof ItemValueOption)[keyof typeof ItemValueOption];

const ITEM_VALUE_TO_VALUE: Record<ItemValueOption, ItemValue> = {
    [ItemValueOption.Cheap]: 'cheap',
    [ItemValueOption.Normal]: 'normal',
    [ItemValueOption.Expensive]: 'expensive',
    [ItemValueOption.Rare]: 'rare',
    [ItemValueOption.Luxury]: 'luxury',
    [ItemValueOption.Dangerous]: 'dangerous',
};

export enum ProductItemIdOption {
    Item18Cassette,
    AudioCassette,
    BlackWaistBag,
    BlackWomensHandbag,
    BlueSneakers,
    Brandy,
    BrickMobilePhone,
    ButterflyKnife,
    CarStereo,
    CassettePlayer,
    CDPlayer,
    ChansonHitsCD,
    CheapCD,
    CheapWatch,
    FlipPhone,
    GoldChain,
    GoldEarrings,
    GoldRing,
    GoldWatch,
    Hawthorn,
    Headphones,
    iPod,
    Jaguar,
    Jeans,
    LMCigarettes,
    LMCigarettes_2,
    LawOfTheTaigaCD,
    LeatherJacket,
    Pager,
    PinkWomensHandbag,
    PrimaCigarettes,
    SilverChain,
    Stimorol,
    SunnyValleyWine,
    TracksuitPants,
    UshankaHat,
    VHSCassette,
    Vodka,
    ZippoLighter,
    Layer37,
}

const PRODUCT_ITEM_ID_TO_VALUE: Record<ProductItemIdOption, string> = {
    [ProductItemIdOption.Item18Cassette]: '18+Cassette',
    [ProductItemIdOption.AudioCassette]: 'AudioCassette',
    [ProductItemIdOption.BlackWaistBag]: 'Black Waist Bag',
    [ProductItemIdOption.BlackWomensHandbag]: "BlackWomen'sHandbag",
    [ProductItemIdOption.BlueSneakers]: 'BlueSneakers',
    [ProductItemIdOption.Brandy]: 'Brandy',
    [ProductItemIdOption.BrickMobilePhone]: 'BrickMobilePhone',
    [ProductItemIdOption.ButterflyKnife]: 'ButterflyKnife',
    [ProductItemIdOption.CarStereo]: 'CarStereo',
    [ProductItemIdOption.CassettePlayer]: 'CassettePlayer',
    [ProductItemIdOption.CDPlayer]: 'CDPlayer',
    [ProductItemIdOption.ChansonHitsCD]: 'ChansonHitsCD',
    [ProductItemIdOption.CheapCD]: 'CheapCD',
    [ProductItemIdOption.CheapWatch]: 'CheapWatch',
    [ProductItemIdOption.FlipPhone]: 'FlipPhone',
    [ProductItemIdOption.GoldChain]: 'GoldChain',
    [ProductItemIdOption.GoldEarrings]: 'GoldEarrings',
    [ProductItemIdOption.GoldRing]: 'GoldRing',
    [ProductItemIdOption.GoldWatch]: 'GoldWatch',
    [ProductItemIdOption.Hawthorn]: 'Hawthorn',
    [ProductItemIdOption.Headphones]: 'Headphones',
    [ProductItemIdOption.iPod]: 'iPod',
    [ProductItemIdOption.Jaguar]: 'Jaguar',
    [ProductItemIdOption.Jeans]: 'Jeans',
    [ProductItemIdOption.LMCigarettes]: 'L&MCigarettes',
    [ProductItemIdOption.LMCigarettes_2]: 'L&MCigarettes_2',
    [ProductItemIdOption.LawOfTheTaigaCD]: 'LawOf theTaigaCD',
    [ProductItemIdOption.LeatherJacket]: 'LeatherJacket',
    [ProductItemIdOption.Pager]: 'Pager',
    [ProductItemIdOption.PinkWomensHandbag]: "PinkWomen'sHandbag",
    [ProductItemIdOption.PrimaCigarettes]: 'PrimaCigarettes',
    [ProductItemIdOption.SilverChain]: 'SilverChain',
    [ProductItemIdOption.Stimorol]: 'Stimorol',
    [ProductItemIdOption.SunnyValleyWine]: 'SunnyValleyWine',
    [ProductItemIdOption.TracksuitPants]: 'TracksuitPants',
    [ProductItemIdOption.UshankaHat]: 'Ushanka Hat',
    [ProductItemIdOption.VHSCassette]: 'VHSCassette',
    [ProductItemIdOption.Vodka]: 'Vodka',
    [ProductItemIdOption.ZippoLighter]: 'ZippoLighter',
    [ProductItemIdOption.Layer37]: 'Layer 37',
};

const PRODUCT_ITEM_ID_TO_CATEGORY: Record<ProductItemIdOption, ItemCategoryOption> = {
    [ProductItemIdOption.Item18Cassette]: ItemCategoryOption.Media,
    [ProductItemIdOption.AudioCassette]: ItemCategoryOption.Media,
    [ProductItemIdOption.BlackWaistBag]: ItemCategoryOption.Clothing,
    [ProductItemIdOption.BlackWomensHandbag]: ItemCategoryOption.Clothing,
    [ProductItemIdOption.BlueSneakers]: ItemCategoryOption.Clothing,
    [ProductItemIdOption.Brandy]: ItemCategoryOption.Food,
    [ProductItemIdOption.BrickMobilePhone]: ItemCategoryOption.Tech,
    [ProductItemIdOption.ButterflyKnife]: ItemCategoryOption.Tech,
    [ProductItemIdOption.CarStereo]: ItemCategoryOption.Tech,
    [ProductItemIdOption.CassettePlayer]: ItemCategoryOption.Media,
    [ProductItemIdOption.CDPlayer]: ItemCategoryOption.Tech,
    [ProductItemIdOption.ChansonHitsCD]: ItemCategoryOption.Media,
    [ProductItemIdOption.CheapCD]: ItemCategoryOption.Media,
    [ProductItemIdOption.CheapWatch]: ItemCategoryOption.Jewelry,
    [ProductItemIdOption.FlipPhone]: ItemCategoryOption.Tech,
    [ProductItemIdOption.GoldChain]: ItemCategoryOption.Jewelry,
    [ProductItemIdOption.GoldEarrings]: ItemCategoryOption.Jewelry,
    [ProductItemIdOption.GoldRing]: ItemCategoryOption.Jewelry,
    [ProductItemIdOption.GoldWatch]: ItemCategoryOption.Jewelry,
    [ProductItemIdOption.Hawthorn]: ItemCategoryOption.Food,
    [ProductItemIdOption.Headphones]: ItemCategoryOption.Tech,
    [ProductItemIdOption.iPod]: ItemCategoryOption.Tech,
    [ProductItemIdOption.Jaguar]: ItemCategoryOption.Tech,
    [ProductItemIdOption.Jeans]: ItemCategoryOption.Clothing,
    [ProductItemIdOption.LMCigarettes]: ItemCategoryOption.Food,
    [ProductItemIdOption.LMCigarettes_2]: ItemCategoryOption.Food,
    [ProductItemIdOption.LawOfTheTaigaCD]: ItemCategoryOption.Media,
    [ProductItemIdOption.LeatherJacket]: ItemCategoryOption.Clothing,
    [ProductItemIdOption.Pager]: ItemCategoryOption.Tech,
    [ProductItemIdOption.PinkWomensHandbag]: ItemCategoryOption.Clothing,
    [ProductItemIdOption.PrimaCigarettes]: ItemCategoryOption.Food,
    [ProductItemIdOption.SilverChain]: ItemCategoryOption.Jewelry,
    [ProductItemIdOption.Stimorol]: ItemCategoryOption.Food,
    [ProductItemIdOption.SunnyValleyWine]: ItemCategoryOption.Food,
    [ProductItemIdOption.TracksuitPants]: ItemCategoryOption.Clothing,
    [ProductItemIdOption.UshankaHat]: ItemCategoryOption.Clothing,
    [ProductItemIdOption.VHSCassette]: ItemCategoryOption.Media,
    [ProductItemIdOption.Vodka]: ItemCategoryOption.Food,
    [ProductItemIdOption.ZippoLighter]: ItemCategoryOption.Tech,
    [ProductItemIdOption.Layer37]: ItemCategoryOption.Tech,
};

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

    private findValueOptionByValue(value: ItemValue) {
        for (const key of Object.values(ItemValueOption)) {
            if (typeof key !== 'number') continue;
            if (ITEM_VALUE_TO_VALUE[key as ItemValueOption] === value) {
                return key as ItemValueOption;
            }
        }

        return ItemValueOption.Cheap;
    }
}
