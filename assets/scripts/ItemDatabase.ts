export const ITEM_KINDS = ['product', 'money', 'bonus'] as const;

export type ItemKind = (typeof ITEM_KINDS)[number];

export const ITEM_CATEGORIES = ['tech', 'clothing', 'food', 'media', 'jewelry'] as const;

export type ItemCategory = (typeof ITEM_CATEGORIES)[number];

export const ITEM_VALUES = ['cheap', 'normal', 'expensive', 'very_expensive', 'luxury'] as const;

export type ItemValue = (typeof ITEM_VALUES)[number];

export type ItemRecord = {
    id: string;
    displayName: string;
    kind: ItemKind;
    category: ItemCategory;
    value: ItemValue;
    price: number;
    iconPath: string;
};

const ITEM_RECORDS: ItemRecord[] = [
    { id: '18+Cassette', displayName: '18+Cassette', kind: 'product', category: 'media', value: 'cheap', price: 15, iconPath: 'assets/Sprites/ItemIcons/18+Cassette.png' },
    { id: 'AudioCassette', displayName: 'AudioCassette', kind: 'product', category: 'media', value: 'cheap', price: 20, iconPath: 'assets/Sprites/ItemIcons/AudioCassette.png' },
    { id: 'BlackWaistBag', displayName: 'Black Waist Bag', kind: 'product', category: 'clothing', value: 'normal', price: 80, iconPath: 'assets/Sprites/ItemIcons/Black Waist Bag.png' },
    { id: 'BlackWomensHandbag', displayName: "BlackWomen'sHandbag", kind: 'product', category: 'clothing', value: 'normal', price: 90, iconPath: "assets/Sprites/ItemIcons/BlackWomen'sHandbag.png" },
    { id: 'BlueSneakers', displayName: 'BlueSneakers', kind: 'product', category: 'clothing', value: 'normal', price: 110, iconPath: 'assets/Sprites/ItemIcons/BlueSneakers.png' },
    { id: 'Brandy', displayName: 'Brandy', kind: 'product', category: 'food', value: 'normal', price: 70, iconPath: 'assets/Sprites/ItemIcons/Brandy.png' },
    { id: 'BrickMobilePhone', displayName: 'BrickMobilePhone', kind: 'product', category: 'tech', value: 'normal', price: 120, iconPath: 'assets/Sprites/ItemIcons/BrickMobilePhone.png' },
    { id: 'ButterflyKnife', displayName: 'ButterflyKnife', kind: 'product', category: 'tech', value: 'very_expensive', price: 300, iconPath: 'assets/Sprites/ItemIcons/ButterflyKnife.png' },
    { id: 'CarStereo', displayName: 'CarStereo', kind: 'product', category: 'tech', value: 'expensive', price: 220, iconPath: 'assets/Sprites/ItemIcons/CarStereo.png' },
    { id: 'CassettePlayer', displayName: 'CassettePlayer', kind: 'product', category: 'media', value: 'expensive', price: 140, iconPath: 'assets/Sprites/ItemIcons/CassettePlayer.png' },
    { id: 'CDPlayer', displayName: 'CDPlayer', kind: 'product', category: 'tech', value: 'expensive', price: 130, iconPath: 'assets/Sprites/ItemIcons/CDPlayer.png' },
    { id: 'ChansonHitsCD', displayName: 'ChansonHitsCD', kind: 'product', category: 'media', value: 'cheap', price: 25, iconPath: 'assets/Sprites/ItemIcons/ChansonHitsCD.png' },
    { id: 'CheapCD', displayName: 'CheapCD', kind: 'product', category: 'media', value: 'cheap', price: 15, iconPath: 'assets/Sprites/ItemIcons/CheapCD.png' },
    { id: 'CheapWatch', displayName: 'CheapWatch', kind: 'product', category: 'jewelry', value: 'normal', price: 40, iconPath: 'assets/Sprites/ItemIcons/CheapWatch.png' },
    { id: 'FlipPhone', displayName: 'FlipPhone', kind: 'product', category: 'tech', value: 'expensive', price: 170, iconPath: 'assets/Sprites/ItemIcons/FlipPhone.png' },
    { id: 'GoldChain', displayName: 'GoldChain', kind: 'product', category: 'jewelry', value: 'luxury', price: 450, iconPath: 'assets/Sprites/ItemIcons/GoldChain.png' },
    { id: 'GoldEarrings', displayName: 'GoldEarrings', kind: 'product', category: 'jewelry', value: 'very_expensive', price: 380, iconPath: 'assets/Sprites/ItemIcons/GoldEarrings.png' },
    { id: 'GoldRing', displayName: 'GoldRing', kind: 'product', category: 'jewelry', value: 'very_expensive', price: 320, iconPath: 'assets/Sprites/ItemIcons/GoldRing.png' },
    { id: 'GoldWatch', displayName: 'GoldWatch', kind: 'product', category: 'jewelry', value: 'luxury', price: 500, iconPath: 'assets/Sprites/ItemIcons/GoldWatch.png' },
    { id: 'Hawthorn', displayName: 'Hawthorn', kind: 'product', category: 'food', value: 'cheap', price: 10, iconPath: 'assets/Sprites/ItemIcons/Hawthorn.png' },
    { id: 'Headphones', displayName: 'Headphones', kind: 'product', category: 'tech', value: 'normal', price: 60, iconPath: 'assets/Sprites/ItemIcons/Headphones.png' },
    { id: 'iPod', displayName: 'iPod', kind: 'product', category: 'tech', value: 'very_expensive', price: 260, iconPath: 'assets/Sprites/ItemIcons/iPod.png' },
    { id: 'Jaguar', displayName: 'Jaguar', kind: 'product', category: 'tech', value: 'luxury', price: 1500, iconPath: 'assets/Sprites/ItemIcons/Jaguar.png' },
    { id: 'Jeans', displayName: 'Jeans', kind: 'product', category: 'clothing', value: 'normal', price: 95, iconPath: 'assets/Sprites/ItemIcons/Jeans.png' },
    { id: 'LMCigarettes', displayName: 'L&MCigarettes', kind: 'product', category: 'food', value: 'cheap', price: 20, iconPath: 'assets/Sprites/ItemIcons/L&MCigarettes.png' },
    { id: 'LMCigarettes_2', displayName: 'L&MCigarettes_2', kind: 'product', category: 'food', value: 'cheap', price: 20, iconPath: 'assets/Sprites/ItemIcons/L&MCigarettes_2.png' },
    { id: 'LawOfTheTaigaCD', displayName: 'LawOf theTaigaCD', kind: 'product', category: 'media', value: 'cheap', price: 30, iconPath: 'assets/Sprites/ItemIcons/LawOf theTaigaCD.png' },
    { id: 'LeatherJacket', displayName: 'LeatherJacket', kind: 'product', category: 'clothing', value: 'expensive', price: 180, iconPath: 'assets/Sprites/ItemIcons/LeatherJacket.png' },
    { id: 'Pager', displayName: 'Pager', kind: 'product', category: 'tech', value: 'normal', price: 90, iconPath: 'assets/Sprites/ItemIcons/Pager.png' },
    { id: 'PinkWomensHandbag', displayName: "PinkWomen'sHandbag", kind: 'product', category: 'clothing', value: 'normal', price: 95, iconPath: "assets/Sprites/ItemIcons/PinkWomen'sHandbag.png" },
    { id: 'PrimaCigarettes', displayName: 'PrimaCigarettes', kind: 'product', category: 'food', value: 'cheap', price: 18, iconPath: 'assets/Sprites/ItemIcons/PrimaCigarettes.png' },
    { id: 'SilverChain', displayName: 'SilverChain', kind: 'product', category: 'jewelry', value: 'very_expensive', price: 280, iconPath: 'assets/Sprites/ItemIcons/SilverChain.png' },
    { id: 'Stimorol', displayName: 'Stimorol', kind: 'product', category: 'food', value: 'cheap', price: 8, iconPath: 'assets/Sprites/ItemIcons/Stimorol.png' },
    { id: 'SunnyValleyWine', displayName: 'SunnyValleyWine', kind: 'product', category: 'food', value: 'normal', price: 60, iconPath: 'assets/Sprites/ItemIcons/SunnyValleyWine.png' },
    { id: 'TracksuitPants', displayName: 'TracksuitPants', kind: 'product', category: 'clothing', value: 'normal', price: 85, iconPath: 'assets/Sprites/ItemIcons/TracksuitPants.png' },
    { id: 'UshankaHat', displayName: 'Ushanka Hat', kind: 'product', category: 'clothing', value: 'normal', price: 70, iconPath: 'assets/Sprites/ItemIcons/Ushanka Hat.png' },
    { id: 'VHSCassette', displayName: 'VHSCassette', kind: 'product', category: 'media', value: 'cheap', price: 18, iconPath: 'assets/Sprites/ItemIcons/VHSCassette.png' },
    { id: 'Vodka', displayName: 'Vodka', kind: 'product', category: 'food', value: 'normal', price: 50, iconPath: 'assets/Sprites/ItemIcons/Vodka.png' },
    { id: 'ZippoLighter', displayName: 'ZippoLighter', kind: 'product', category: 'tech', value: 'normal', price: 75, iconPath: 'assets/Sprites/ItemIcons/ZippoLighter.png' },
    { id: 'Layer37', displayName: 'Layer 37', kind: 'product', category: 'tech', value: 'normal', price: 100, iconPath: 'assets/Sprites/ItemIcons/РЎР»РѕР№ 37.png' },
];

export class ItemDatabase {
    public static getAll(): readonly ItemRecord[] {
        return ITEM_RECORDS;
    }

    public static getById(id: string): ItemRecord | null {
        const normalizedId = id.trim();
        if (!normalizedId) return null;

        return ITEM_RECORDS.find((item) => item.id === normalizedId) ?? null;
    }

    public static getByKind(kind: ItemKind): ItemRecord[] {
        return ITEM_RECORDS.filter((item) => item.kind === kind);
    }

    public static getByCategory(category: ItemCategory): ItemRecord[] {
        return ITEM_RECORDS.filter((item) => item.category === category);
    }

    public static getProductIds(): string[] {
        return ITEM_RECORDS
            .filter((item) => item.kind === 'product')
            .map((item) => item.id);
    }
}
