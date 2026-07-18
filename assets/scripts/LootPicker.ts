import {
    ITEM_CATEGORIES,
    ITEM_VALUES,
    ItemDatabase,
    type ItemCategory,
    type ItemRecord,
    type ItemValue,
} from './ItemDatabase';
import {
    LootProgression,
    pickWeightedCategory,
    pickWeightedIndex,
    type LootHeightBand,
} from './LootProgression';

export function pickLootItem(
    records: readonly ItemRecord[],
    excludeId?: string,
    options?: { heightBand?: LootHeightBand; worldY?: number },
): ItemRecord | null {
    const items = records.filter((item) => {
        if (item.kind !== 'item') return false;
        if (excludeId && item.id === excludeId) return false;
        return true;
    });

    if (items.length === 0) {
        return null;
    }

    const heightBand = options?.heightBand
        ?? (options?.worldY !== undefined
            ? LootProgression.resolveHeightBand(options.worldY)
            : 'low');

    const categoryWeights = LootProgression.getCategoryWeights();
    const availableCategories = ITEM_CATEGORIES.filter((category) =>
        items.some((item) => item.category === category),
    );

    const restrictedWeights = Object.fromEntries(
        availableCategories.map((category) => [category, categoryWeights[category] ?? 0]),
    ) as Record<ItemCategory, number>;

    let category = pickWeightedCategory(restrictedWeights);
    if (!category && availableCategories.length > 0) {
        category = availableCategories[Math.floor(Math.random() * availableCategories.length)];
    }

    if (!category) {
        return items[Math.floor(Math.random() * items.length)] ?? null;
    }

    const categoryItems = items.filter((item) => item.category === category);
    const valueWeights = LootProgression.getValueWeights(heightBand);
    const picked = pickFromCategoryByValue(categoryItems, valueWeights);
    if (picked) {
        return picked;
    }

    return categoryItems[Math.floor(Math.random() * categoryItems.length)]
        ?? items[Math.floor(Math.random() * items.length)]
        ?? null;
}

function pickFromCategoryByValue(
    categoryItems: readonly ItemRecord[],
    valueWeights: Record<ItemValue, number>,
): ItemRecord | null {
    if (categoryItems.length === 0) {
        return null;
    }

    const weightedValues = ITEM_VALUES
        .map((value) => ({
            value,
            weight: Math.max(0, valueWeights[value] ?? 0),
            items: categoryItems.filter((item) => item.value === value),
        }))
        .filter((entry) => entry.weight > 0 && entry.items.length > 0);

    if (weightedValues.length > 0) {
        const index = pickWeightedIndex(weightedValues.map((entry) => entry.weight));
        const pool = weightedValues[Math.max(0, index)]?.items ?? weightedValues[0].items;
        return pool[Math.floor(Math.random() * pool.length)] ?? null;
    }

    const preferredOrder = ITEM_VALUES
        .slice()
        .sort((left, right) => (valueWeights[right] ?? 0) - (valueWeights[left] ?? 0));

    for (const value of preferredOrder) {
        const pool = categoryItems.filter((item) => item.value === value);
        if (pool.length > 0) {
            return pool[Math.floor(Math.random() * pool.length)] ?? null;
        }
    }

    return categoryItems[Math.floor(Math.random() * categoryItems.length)] ?? null;
}

ItemDatabase.registerLootPicker(pickLootItem);
