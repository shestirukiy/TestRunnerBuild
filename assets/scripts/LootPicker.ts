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
} from './LootProgression';

export function pickLootItem(
    records: readonly ItemRecord[],
    excludeId?: string,
): ItemRecord | null {
    const items = records.filter((item) => {
        if (item.kind !== 'item') return false;
        if (excludeId && item.id === excludeId) return false;
        return true;
    });

    if (items.length === 0) {
        return null;
    }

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
    const valueWeights = LootProgression.getValueWeights();
    const picked = pickFromCategoryByValue(categoryItems, valueWeights);
    if (picked) {
        LootProgression.notePickedItem(picked.id, picked.value);
        return picked;
    }

    // Категория выпала, но в ней нет предметов разрешённых тиров — возьми любую другую с валидным тиром.
    const fallbackCategories = availableCategories.filter((candidate) => candidate !== category);
    for (const fallbackCategory of fallbackCategories) {
        const fallbackItems = items.filter((item) => item.category === fallbackCategory);
        const fallbackPicked = pickFromCategoryByValue(fallbackItems, valueWeights);
        if (fallbackPicked) {
            LootProgression.notePickedItem(fallbackPicked.id, fallbackPicked.value);
            return fallbackPicked;
        }
    }

    const anyAllowed = pickFromCategoryByValue(items, valueWeights);
    if (anyAllowed) {
        LootProgression.notePickedItem(anyAllowed.id, anyAllowed.value);
        return anyAllowed;
    }

    // Совсем крайний случай: только cheap/normal из всего пула.
    const safePool = items.filter((item) => item.value === 'cheap' || item.value === 'normal');
    if (safePool.length > 0) {
        return safePool[Math.floor(Math.random() * safePool.length)] ?? null;
    }

    return items[Math.floor(Math.random() * items.length)] ?? null;
}

function pickFromCategoryByValue(
    categoryItems: readonly ItemRecord[],
    valueWeights: Record<ItemValue, number>,
): ItemRecord | null {
    if (categoryItems.length === 0) {
        return null;
    }

    const recentHigh = new Set(LootProgression.getRecentHighTier());

    const weightedValues = ITEM_VALUES
        .map((value) => {
            let pool = categoryItems.filter((item) => item.value === value);
            if (value === 'rare' || value === 'luxury' || value === 'dangerous') {
                const withoutRecent = pool.filter((item) => !recentHigh.has(item.id));
                if (withoutRecent.length > 0) {
                    pool = withoutRecent;
                }
            }

            return {
                value,
                weight: Math.max(0, valueWeights[value] ?? 0),
                items: pool,
            };
        })
        .filter((entry) => entry.weight > 0 && entry.items.length > 0);

    if (weightedValues.length > 0) {
        const index = pickWeightedIndex(weightedValues.map((entry) => entry.weight));
        const pool = weightedValues[Math.max(0, index)]?.items ?? weightedValues[0].items;
        return pool[Math.floor(Math.random() * pool.length)] ?? null;
    }

    // Не брать rare/luxury/dangerous при весе 0 — только тиры с положительным весом.
    return null;
}

ItemDatabase.registerLootPicker(pickLootItem);
