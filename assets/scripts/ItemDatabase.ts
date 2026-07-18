import { Color } from 'cc';

export const ITEM_KINDS = ['item', 'money', 'bonus'] as const;

export type ItemKind = (typeof ITEM_KINDS)[number];

export const ITEM_CATEGORIES = ['tech', 'clothing', 'food', 'media', 'jewelry'] as const;

export type ItemCategory = (typeof ITEM_CATEGORIES)[number];

export const ITEM_VALUES = ['cheap', 'normal', 'expensive', 'rare', 'luxury', 'dangerous'] as const;

export type ItemValue = (typeof ITEM_VALUES)[number];

export enum CollectibleKindOption {
    Item,
    Money,
    Bonus,
}

export const ITEM_KIND_TO_VALUE: Record<CollectibleKindOption, ItemKind> = {
    [CollectibleKindOption.Item]: 'item',
    [CollectibleKindOption.Money]: 'money',
    [CollectibleKindOption.Bonus]: 'bonus',
};

export enum ItemCategoryOption {
    Tech,
    Clothing,
    Food,
    Media,
    Jewelry,
}

export const ITEM_CATEGORY_TO_VALUE: Record<ItemCategoryOption, ItemCategory> = {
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

export const ITEM_VALUE_TO_VALUE: Record<ItemValueOption, ItemValue> = {
    [ItemValueOption.Cheap]: 'cheap',
    [ItemValueOption.Normal]: 'normal',
    [ItemValueOption.Expensive]: 'expensive',
    [ItemValueOption.Rare]: 'rare',
    [ItemValueOption.Luxury]: 'luxury',
    [ItemValueOption.Dangerous]: 'dangerous',
};

const DEFAULT_ITEM_VALUE_TO_OUTLINE_COLOR: Record<ItemValue, Color> = {
    cheap: Color.WHITE.clone(),
    normal: new Color(64, 255, 106, 255),
    expensive: new Color(59, 167, 255, 255),
    rare: new Color(180, 92, 255, 255),
    luxury: new Color(255, 210, 60, 255),
    dangerous: new Color(255, 52, 52, 255),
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
    Coffee,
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

export const PRODUCT_ITEM_ID_TO_VALUE: Record<ProductItemIdOption, string> = {
    [ProductItemIdOption.Item18Cassette]: '18+Cassette',
    [ProductItemIdOption.AudioCassette]: 'AudioCassette',
    [ProductItemIdOption.BlackWaistBag]: 'BlackWaistBag',
    [ProductItemIdOption.BlackWomensHandbag]: 'BlackWomensHandbag',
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
    [ProductItemIdOption.Coffee]: 'Coffee',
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
    [ProductItemIdOption.LMCigarettes]: 'LMCigarettes',
    [ProductItemIdOption.LMCigarettes_2]: 'LMCigarettes_2',
    [ProductItemIdOption.LawOfTheTaigaCD]: 'LawOfTheTaigaCD',
    [ProductItemIdOption.LeatherJacket]: 'LeatherJacket',
    [ProductItemIdOption.Pager]: 'Pager',
    [ProductItemIdOption.PinkWomensHandbag]: 'PinkWomensHandbag',
    [ProductItemIdOption.PrimaCigarettes]: 'PrimaCigarettes',
    [ProductItemIdOption.SilverChain]: 'SilverChain',
    [ProductItemIdOption.Stimorol]: 'Stimorol',
    [ProductItemIdOption.SunnyValleyWine]: 'SunnyValleyWine',
    [ProductItemIdOption.TracksuitPants]: 'TracksuitPants',
    [ProductItemIdOption.UshankaHat]: 'UshankaHat',
    [ProductItemIdOption.VHSCassette]: 'VHSCassette',
    [ProductItemIdOption.Vodka]: 'Vodka',
    [ProductItemIdOption.ZippoLighter]: 'ZippoLighter',
    [ProductItemIdOption.Layer37]: 'Layer37',
};

export const PRODUCT_ITEM_ID_TO_CATEGORY: Record<ProductItemIdOption, ItemCategoryOption> = {
    [ProductItemIdOption.Item18Cassette]: ItemCategoryOption.Media,
    [ProductItemIdOption.AudioCassette]: ItemCategoryOption.Media,
    [ProductItemIdOption.BlackWaistBag]: ItemCategoryOption.Clothing,
    [ProductItemIdOption.BlackWomensHandbag]: ItemCategoryOption.Clothing,
    [ProductItemIdOption.BlueSneakers]: ItemCategoryOption.Clothing,
    [ProductItemIdOption.Brandy]: ItemCategoryOption.Food,
    [ProductItemIdOption.BrickMobilePhone]: ItemCategoryOption.Tech,
    [ProductItemIdOption.ButterflyKnife]: ItemCategoryOption.Jewelry,
    [ProductItemIdOption.CarStereo]: ItemCategoryOption.Tech,
    [ProductItemIdOption.CassettePlayer]: ItemCategoryOption.Tech,
    [ProductItemIdOption.CDPlayer]: ItemCategoryOption.Tech,
    [ProductItemIdOption.ChansonHitsCD]: ItemCategoryOption.Media,
    [ProductItemIdOption.CheapCD]: ItemCategoryOption.Media,
    [ProductItemIdOption.CheapWatch]: ItemCategoryOption.Jewelry,
    [ProductItemIdOption.Coffee]: ItemCategoryOption.Food,
    [ProductItemIdOption.FlipPhone]: ItemCategoryOption.Tech,
    [ProductItemIdOption.GoldChain]: ItemCategoryOption.Jewelry,
    [ProductItemIdOption.GoldEarrings]: ItemCategoryOption.Jewelry,
    [ProductItemIdOption.GoldRing]: ItemCategoryOption.Jewelry,
    [ProductItemIdOption.GoldWatch]: ItemCategoryOption.Jewelry,
    [ProductItemIdOption.Hawthorn]: ItemCategoryOption.Food,
    [ProductItemIdOption.Headphones]: ItemCategoryOption.Tech,
    [ProductItemIdOption.iPod]: ItemCategoryOption.Tech,
    [ProductItemIdOption.Jaguar]: ItemCategoryOption.Food,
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
    [ProductItemIdOption.Layer37]: ItemCategoryOption.Media,
};

export type ItemRecord = {
    id: string;
    displayName: string;
    kind: ItemKind;
    category: ItemCategory;
    value: ItemValue;
    price: number;
    iconUuid: string;
};

const DEFAULT_ITEM_RECORDS: ItemRecord[] = [
    { id: '18+Cassette', displayName: '18+Cassette', kind: 'item', category: 'media', value: 'dangerous', price: 8500, iconUuid: '5ee66c8c-bd3d-4216-863e-3503e6289fe7@f9941' },
    { id: 'AudioCassette', displayName: 'AudioCassette', kind: 'item', category: 'media', value: 'cheap', price: 20, iconUuid: 'd7dd3f55-d19c-4e86-937a-7cddc6860009@f9941' },
    { id: 'BlackWaistBag', displayName: 'Black Waist Bag', kind: 'item', category: 'clothing', value: 'cheap', price: 45, iconUuid: 'cdfbdb50-366f-44ce-80ba-b56ec21bfec9@f9941' },
    { id: 'BlackWomensHandbag', displayName: "BlackWomen'sHandbag", kind: 'item', category: 'clothing', value: 'expensive', price: 260, iconUuid: '7dba7a75-8591-4744-8a71-927ab14b04ac@f9941' },
    { id: 'BlueSneakers', displayName: 'BlueSneakers', kind: 'item', category: 'clothing', value: 'cheap', price: 80, iconUuid: 'a6ba19d5-481b-439c-8117-f4d26745efa1@f9941' },
    { id: 'Brandy', displayName: 'Brandy', kind: 'item', category: 'food', value: 'rare', price: 450, iconUuid: 'b1e75c7b-61a1-473f-b63d-95fbb4ab93c4@f9941' },
    { id: 'BrickMobilePhone', displayName: 'BrickMobilePhone', kind: 'item', category: 'tech', value: 'expensive', price: 950, iconUuid: '2b76807b-8f48-446a-979b-022c414723b9@f9941' },
    { id: 'ButterflyKnife', displayName: 'ButterflyKnife', kind: 'item', category: 'jewelry', value: 'dangerous', price: 10000, iconUuid: 'e36d10d3-ae60-49f4-8f21-9b5a19a37602@f9941' },
    { id: 'CarStereo', displayName: 'CarStereo', kind: 'item', category: 'tech', value: 'expensive', price: 800, iconUuid: '9b9c726a-9e53-484f-90c5-ee4a0fa6495a@f9941' },
    { id: 'CassettePlayer', displayName: 'CassettePlayer', kind: 'item', category: 'tech', value: 'rare', price: 380, iconUuid: '19945604-9beb-4774-8948-651f3c5691ad@f9941' },
    { id: 'CDPlayer', displayName: 'CDPlayer', kind: 'item', category: 'tech', value: 'rare', price: 480, iconUuid: 'b1e771fa-4bb9-4c92-8ddd-29bc645cf5ed@f9941' },
    { id: 'ChansonHitsCD', displayName: 'ChansonHitsCD', kind: 'item', category: 'media', value: 'rare', price: 120, iconUuid: '19236c2f-123c-4dcd-aad8-39a1b0b6c652@f9941' },
    { id: 'CheapCD', displayName: 'CheapCD', kind: 'item', category: 'media', value: 'cheap', price: 60, iconUuid: '4e0b86f7-72bb-4940-b66e-15dabdbdf7b4@f9941' },
    { id: 'CheapWatch', displayName: 'CheapWatch', kind: 'item', category: 'jewelry', value: 'cheap', price: 50, iconUuid: 'd8adecfb-16a3-40bf-9bff-c726124753e1@f9941' },
    { id: 'Coffee', displayName: 'Jacobs Monarch', kind: 'item', category: 'food', value: 'expensive', price: 250, iconUuid: '1341f45b-d4a4-487f-9147-3a0ca659f430@f9941' },
    { id: 'FlipPhone', displayName: 'FlipPhone', kind: 'item', category: 'tech', value: 'rare', price: 1600, iconUuid: 'f18c956a-50a9-4630-a684-265d78c6851a@f9941' },
    { id: 'GoldChain', displayName: 'GoldChain', kind: 'item', category: 'jewelry', value: 'luxury', price: 3500, iconUuid: '610455f6-3b4f-4339-9285-6cc081788925@f9941' },
    { id: 'GoldEarrings', displayName: 'GoldEarrings', kind: 'item', category: 'jewelry', value: 'rare', price: 900, iconUuid: '19e9911d-e41f-4539-860a-44a2f90259fb@f9941' },
    { id: 'GoldRing', displayName: 'GoldRing', kind: 'item', category: 'jewelry', value: 'rare', price: 1100, iconUuid: '2d244efc-1ae6-416b-81da-06a2efdbb96a@f9941' },
    { id: 'GoldWatch', displayName: 'GoldWatch', kind: 'item', category: 'jewelry', value: 'luxury', price: 6000, iconUuid: '33c3e9a6-68f2-48c0-8967-8d16cbf67d4e@f9941' },
    { id: 'Hawthorn', displayName: 'Hawthorn', kind: 'item', category: 'food', value: 'cheap', price: 10, iconUuid: '212221ae-f722-44a9-914a-b6e92be25399@f9941' },
    { id: 'Headphones', displayName: 'Headphones', kind: 'item', category: 'tech', value: 'cheap', price: 55, iconUuid: '5028606e-179f-47a7-a8d2-35cb2f289904@f9941' },
    { id: 'iPod', displayName: 'iPod', kind: 'item', category: 'tech', value: 'luxury', price: 5000, iconUuid: '5289a321-8d89-49fa-9ee9-08d6624533d3@f9941' },
    { id: 'Jaguar', displayName: 'Jaguar', kind: 'item', category: 'food', value: 'cheap', price: 40, iconUuid: 'ae64b683-11c8-4f08-b157-0e76a3330cf6@f9941' },
    { id: 'Jeans', displayName: 'Jeans', kind: 'item', category: 'clothing', value: 'normal', price: 220, iconUuid: 'c5cd4bff-584e-47d1-8038-cc28f596aa47@f9941' },
    { id: 'LMCigarettes', displayName: 'L&M Red', kind: 'item', category: 'food', value: 'cheap', price: 20, iconUuid: 'b6220415-e73b-4b52-b400-75d984f940be@f9941' },
    { id: 'LMCigarettes_2', displayName: 'L&M Blue', kind: 'item', category: 'food', value: 'cheap', price: 20, iconUuid: '955612d2-859c-48c0-887e-d0ce91b6706f@f9941' },
    { id: 'LawOfTheTaigaCD', displayName: 'Law Of The Taiga CD', kind: 'item', category: 'media', value: 'rare', price: 120, iconUuid: 'f614dc98-36b7-4dcb-b918-6c2821fa5cc3@f9941' },
    { id: 'LeatherJacket', displayName: 'LeatherJacket', kind: 'item', category: 'clothing', value: 'rare', price: 850, iconUuid: 'f11e8c63-6cf3-4349-b96f-6a9d0839f963@f9941' },
    { id: 'Pager', displayName: 'Pager', kind: 'item', category: 'tech', value: 'normal', price: 150, iconUuid: 'd489a932-07b9-47ef-9137-0e814630951a@f9941' },
    { id: 'PinkWomensHandbag', displayName: "PinkWomen'sHandbag", kind: 'item', category: 'clothing', value: 'normal', price: 160, iconUuid: 'e0ea53f0-c15a-4df0-a708-bf3a2738ca13@f9941' },
    { id: 'PrimaCigarettes', displayName: 'PrimaCigarettes', kind: 'item', category: 'food', value: 'cheap', price: 15, iconUuid: '60beef51-6105-4816-a5f7-a743a663385f@f9941' },
    { id: 'SilverChain', displayName: 'SilverChain', kind: 'item', category: 'jewelry', value: 'normal', price: 280, iconUuid: 'e0a02bd2-6680-4b18-bc49-f4a36d8e8361@f9941' },
    { id: 'Stimorol', displayName: 'Stimorol', kind: 'item', category: 'food', value: 'cheap', price: 5, iconUuid: 'a7e9be5d-f50d-4441-a3fe-e72e22d0f9a3@f9941' },
    { id: 'SunnyValleyWine', displayName: 'SunnyValleyWine', kind: 'item', category: 'food', value: 'normal', price: 160, iconUuid: 'b9e512f6-89ad-44de-892c-689b71441086@f9941' },
    { id: 'TracksuitPants', displayName: 'TracksuitPants', kind: 'item', category: 'clothing', value: 'cheap', price: 70, iconUuid: '7cecd12c-7f91-4f95-84b7-0dce613b47c3@f9941' },
    { id: 'UshankaHat', displayName: 'Ushanka Hat', kind: 'item', category: 'clothing', value: 'expensive', price: 280, iconUuid: '34055bd1-02da-4151-9edc-5b3761bae445@f9941' },
    { id: 'VHSCassette', displayName: 'VHSCassette', kind: 'item', category: 'media', value: 'cheap', price: 25, iconUuid: '74b18f5a-9d38-4d7a-b068-e1695b78e456@f9941' },
    { id: 'Vodka', displayName: 'Vodka', kind: 'item', category: 'food', value: 'cheap', price: 70, iconUuid: 'e588202e-8214-4380-984c-dba553413f62@f9941' },
    { id: 'ZippoLighter', displayName: 'ZippoLighter', kind: 'item', category: 'tech', value: 'expensive', price: 650, iconUuid: '0e517a56-dd54-43b0-b2e7-cd53a72dddb3@f9941' },
    { id: 'Layer37', displayName: 'Console Cartridge', kind: 'item', category: 'media', value: 'normal', price: 150, iconUuid: 'b3645882-ea58-4276-9095-a76db4cd17ba@f9941' },
];

const ICON_UUID_BY_ID = DEFAULT_ITEM_RECORDS.reduce<Record<string, string>>((iconsById, item) => {
    iconsById[item.id] = item.iconUuid;
    return iconsById;
}, {});

const DEFAULT_ITEM_VALUE_DROP_WEIGHT: Record<ItemValue, number> = {
    cheap: 40,
    normal: 30,
    expensive: 15,
    rare: 10,
    luxury: 3,
    dangerous: 2,
};

export class ItemDatabase {
    private static records: ItemRecord[] = DEFAULT_ITEM_RECORDS.map((entry) => ({ ...entry }));
    private static outlineColorResolver: ((value: ItemValue) => Color) | null = null;
    private static valueWeightResolver: ((value: ItemValue) => number) | null = null;

    public static resetToDefaults() {
        ItemDatabase.records = DEFAULT_ITEM_RECORDS.map((entry) => ({ ...entry }));
    }

    public static registerRecords(records: ItemRecord[]) {
        if (records.length === 0) {
            console.warn('[ItemDatabase] Ignored empty item database records.');
            return;
        }

        ItemDatabase.records = records;
    }

    public static registerRecordsFromCsv(csvText: string) {
        ItemDatabase.registerRecords(parseItemRecordsFromCsv(csvText));
    }

    public static registerOutlineColorResolver(resolver: ((value: ItemValue) => Color) | null) {
        ItemDatabase.outlineColorResolver = resolver;
    }

    public static registerValueWeightResolver(resolver: ((value: ItemValue) => number) | null) {
        ItemDatabase.valueWeightResolver = resolver;
    }

    public static getAll(): readonly ItemRecord[] {
        return ItemDatabase.records;
    }

    public static getById(id: string): ItemRecord | null {
        const normalizedId = id.trim();
        if (!normalizedId) return null;

        return ItemDatabase.records.find((item) => item.id === normalizedId) ?? null;
    }

    public static getByKind(kind: ItemKind): ItemRecord[] {
        return ItemDatabase.records.filter((item) => item.kind === kind);
    }

    public static getByCategory(category: ItemCategory): ItemRecord[] {
        return ItemDatabase.records.filter((item) => item.category === category);
    }

    public static getOutlineColorByValue(value: ItemValue) {
        return ItemDatabase.outlineColorResolver?.(value)
            ?? DEFAULT_ITEM_VALUE_TO_OUTLINE_COLOR[value].clone();
    }

    public static getDropWeightByValue(value: ItemValue) {
        const resolvedWeight = ItemDatabase.valueWeightResolver?.(value);
        if (resolvedWeight !== undefined && Number.isFinite(resolvedWeight)) {
            return Math.max(0, resolvedWeight);
        }

        return DEFAULT_ITEM_VALUE_DROP_WEIGHT[value];
    }

    private static lootPicker: ((
        records: readonly ItemRecord[],
        excludeId?: string,
        options?: { heightBand?: import('./LootProgression').LootHeightBand; worldY?: number },
    ) => ItemRecord | null) | null = null;

    public static registerLootPicker(
        picker: ((
            records: readonly ItemRecord[],
            excludeId?: string,
            options?: { heightBand?: import('./LootProgression').LootHeightBand; worldY?: number },
        ) => ItemRecord | null) | null,
    ) {
        ItemDatabase.lootPicker = picker;
    }

    public static pickRandomItem(
        excludeId?: string,
        options?: { heightBand?: import('./LootProgression').LootHeightBand; worldY?: number },
    ): ItemRecord | null {
        if (ItemDatabase.lootPicker) {
            return ItemDatabase.lootPicker(ItemDatabase.records, excludeId, options);
        }

        const items = ItemDatabase.records.filter((item) => {
            if (item.kind !== 'item') return false;
            if (excludeId && item.id === excludeId) return false;
            return true;
        });
        if (items.length === 0) return null;
        return items[Math.floor(Math.random() * items.length)] ?? null;
    }

    public static getItemIds(): string[] {
        return ItemDatabase.records
            .filter((item) => item.kind === 'item')
            .map((item) => item.id);
    }
}

function parseItemRecordsFromCsv(csvText: string): ItemRecord[] {
    const [headerLine, ...lines] = csvText
        .replace(/^\uFEFF/, '')
        .split(/\r?\n/)
        .filter((line) => line.trim().length > 0);

    if (!headerLine) return [];

    const headers = parseCsvLine(headerLine).map((header) => header.trim());
    const headerIndex = new Map(headers.map((header, index) => [header, index]));

    return lines
        .map((line, lineIndex) => parseItemRecordCsvLine(line, headerIndex, lineIndex + 2))
        .filter((record): record is ItemRecord => record !== null);
}

function parseItemRecordCsvLine(line: string, headerIndex: Map<string, number>, lineNumber: number): ItemRecord | null {
    const fields = parseCsvLine(line);
    const id = readCsvField(fields, headerIndex, 'id');
    const displayName = readCsvField(fields, headerIndex, 'displayName') || id;
    const kind = normalizeItemKind(readCsvField(fields, headerIndex, 'kind'));
    const category = readCsvField(fields, headerIndex, 'category').toLowerCase() as ItemCategory;
    const value = readCsvField(fields, headerIndex, 'value').toLowerCase() as ItemValue;
    const price = Number(readCsvField(fields, headerIndex, 'price'));
    const iconUuid = ICON_UUID_BY_ID[id];

    if (!id || !kind || !isItemCategory(category) || !isItemValue(value) || !Number.isFinite(price) || !iconUuid) {
        console.warn(`[ItemDatabase] Skipped invalid CSV row ${lineNumber}: ${line}`);
        return null;
    }

    return { id, displayName, kind, category, value, price, iconUuid };
}

function parseCsvLine(line: string): string[] {
    const fields: string[] = [];
    let current = '';
    let inQuotes = false;

    for (let index = 0; index < line.length; index++) {
        const char = line[index];
        const nextChar = line[index + 1];

        if (char === '"' && inQuotes && nextChar === '"') {
            current += '"';
            index++;
            continue;
        }

        if (char === '"') {
            inQuotes = !inQuotes;
            continue;
        }

        if (char === ',' && !inQuotes) {
            fields.push(current.trim());
            current = '';
            continue;
        }

        current += char;
    }

    fields.push(current.trim());
    return fields;
}

function readCsvField(fields: string[], headerIndex: Map<string, number>, fieldName: string) {
    const index = headerIndex.get(fieldName);
    return index === undefined ? '' : fields[index]?.trim() ?? '';
}

function normalizeItemKind(kind: string): ItemKind | null {
    const normalizedKind = kind.toLowerCase();
    if (normalizedKind === 'product') return 'item';
    return isItemKind(normalizedKind) ? normalizedKind : null;
}

function isItemKind(kind: string): kind is ItemKind {
    return (ITEM_KINDS as readonly string[]).includes(kind);
}

function isItemCategory(category: string): category is ItemCategory {
    return (ITEM_CATEGORIES as readonly string[]).includes(category);
}

function isItemValue(value: string): value is ItemValue {
    return (ITEM_VALUES as readonly string[]).includes(value);
}

