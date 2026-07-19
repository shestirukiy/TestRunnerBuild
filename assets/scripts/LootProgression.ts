import { find } from 'cc';
import type { ItemCategory, ItemValue } from './ItemDatabase';
import { ITEM_CATEGORIES } from './ItemDatabase';
import { LootProgressionSettings } from './LootProgressionSettings';

/** Линия высоты лута: 0 = ItemsL0 (земля) … 4 = ItemsL4 (верх). */
export type LootHeightLane = 0 | 1 | 2 | 3 | 4;

export type LootPhaseWeights = Record<ItemValue, number>;

const DEFAULT_PHASE_WEIGHTS: LootPhaseWeights[] = [
    { cheap: 70, normal: 25, expensive: 5, rare: 0, luxury: 0, dangerous: 0 },
    { cheap: 50, normal: 38, expensive: 12, rare: 0, luxury: 0, dangerous: 0 },
    { cheap: 34, normal: 38, expensive: 24, rare: 4, luxury: 0, dangerous: 0 },
    { cheap: 22, normal: 32, expensive: 28, rare: 10, luxury: 5, dangerous: 3 },
];

const DEFAULT_DISTANCE_THRESHOLDS = [0, 8000, 22000, 45000];
const DEFAULT_SALES_THRESHOLDS = [0, 3000, 10000, 22000];
const DEFAULT_CATEGORY_WEIGHT = 22;
const DEFAULT_JEWELRY_WEIGHT = 12;

const DEFAULT_VALUE_HEIGHT_LANE: Record<ItemValue, LootHeightLane> = {
    cheap: 0,
    normal: 1,
    expensive: 2,
    rare: 3,
    luxury: 3,
    dangerous: 3,
};

export class LootProgression {
    private static runDistance = 0;
    private static totalSold = 0;
    private static settings: LootProgressionSettings | null = null;
    private static readonly recentHighTier: string[] = [];
    private static readonly recentHighTierLimit = 4;

    public static registerSettings(settings: LootProgressionSettings | null) {
        LootProgression.settings = settings;
    }

    public static reset() {
        LootProgression.runDistance = 0;
        LootProgression.totalSold = 0;
        LootProgression.recentHighTier.length = 0;
    }

    public static notePickedItem(itemId: string, value: ItemValue) {
        if (value !== 'rare' && value !== 'luxury' && value !== 'dangerous') {
            return;
        }

        LootProgression.recentHighTier.push(itemId);
        while (LootProgression.recentHighTier.length > LootProgression.recentHighTierLimit) {
            LootProgression.recentHighTier.shift();
        }
    }

    public static getRecentHighTier(): readonly string[] {
        return LootProgression.recentHighTier;
    }

    public static addDistance(delta: number) {
        if (!Number.isFinite(delta) || delta <= 0) {
            return;
        }

        LootProgression.runDistance += delta;
    }

    public static setDistance(distance: number) {
        LootProgression.runDistance = Math.max(0, distance);
    }

    public static addSoldAmount(amount: number) {
        if (!Number.isFinite(amount) || amount <= 0) {
            return;
        }

        LootProgression.totalSold += amount;
    }

    public static getRunDistance() {
        return LootProgression.runDistance;
    }

    public static getTotalSold() {
        return LootProgression.totalSold;
    }

    public static getPhase(): number {
        const distancePhase = LootProgression.resolvePhaseIndex(
            LootProgression.runDistance,
            LootProgression.getDistanceThresholds(),
        );
        const salesPhase = LootProgression.resolvePhaseIndex(
            LootProgression.totalSold,
            LootProgression.getSalesThresholds(),
        );
        const salesBonus = Math.max(0, salesPhase - distancePhase);
        const cappedBonus = Math.min(
            LootProgression.getMaxSalesPhaseBonus(),
            salesBonus,
        );

        return Math.min(
            LootProgression.getPhaseWeightsTable().length - 1,
            distancePhase + cappedBonus,
        );
    }

    public static getValueWeights(): LootPhaseWeights {
        const phase = LootProgression.getPhase();
        const table = LootProgression.getPhaseWeightsTable();
        return { ...(table[phase] ?? table[0] ?? DEFAULT_PHASE_WEIGHTS[0]) };
    }

    /** Какую метку ItemsL0–L4 использовать для тира предмета. */
    public static getHeightLaneForValue(value: ItemValue): LootHeightLane {
        const settings = LootProgression.resolveSettings();
        const raw = settings?.getHeightLaneForValue(value)
            ?? DEFAULT_VALUE_HEIGHT_LANE[value]
            ?? 0;
        return Math.max(0, Math.min(4, Math.floor(raw))) as LootHeightLane;
    }

    public static getCategoryWeights(): Record<ItemCategory, number> {
        const settings = LootProgression.resolveSettings();
        const equal = settings?.equalCategoryWeight ?? DEFAULT_CATEGORY_WEIGHT;
        const jewelry = settings?.jewelryCategoryWeight ?? DEFAULT_JEWELRY_WEIGHT;

        return {
            tech: equal,
            clothing: equal,
            food: equal,
            media: equal,
            jewelry,
        };
    }

    public static getSingleSellMultiplier() {
        const settings = LootProgression.resolveSettings();
        return Math.max(0.05, Math.min(1, settings?.singleSellMultiplier ?? 0.4));
    }

    public static getTripleBonusMultiplier() {
        const settings = LootProgression.resolveSettings();
        return Math.max(0, settings?.tripleBonusMultiplier ?? 2);
    }

    private static resolvePhaseIndex(value: number, thresholds: readonly number[]) {
        let phase = 0;
        for (let index = 0; index < thresholds.length; index++) {
            if (value >= thresholds[index]) {
                phase = index;
            }
        }

        return phase;
    }

    private static getDistanceThresholds() {
        const settings = LootProgression.resolveSettings();
        const thresholds = settings?.distancePhaseThresholds;
        if (thresholds && thresholds.length > 0) {
            return thresholds;
        }

        return DEFAULT_DISTANCE_THRESHOLDS;
    }

    private static getSalesThresholds() {
        const settings = LootProgression.resolveSettings();
        const thresholds = settings?.salesPhaseThresholds;
        if (thresholds && thresholds.length > 0) {
            return thresholds;
        }

        return DEFAULT_SALES_THRESHOLDS;
    }

    private static getMaxSalesPhaseBonus() {
        return Math.max(0, Math.floor(LootProgression.resolveSettings()?.maxSalesPhaseBonus ?? 2));
    }

    private static getPhaseWeightsTable(): LootPhaseWeights[] {
        const settings = LootProgression.resolveSettings();
        const custom = settings?.buildPhaseWeightsTable();
        if (custom && custom.length > 0) {
            return custom;
        }

        return DEFAULT_PHASE_WEIGHTS;
    }

    private static resolveSettings(): LootProgressionSettings | null {
        if (LootProgression.settings?.isValid) {
            return LootProgression.settings;
        }

        const found = find('Canvas/GameManager')?.getComponent(LootProgressionSettings)
            ?? find('GameManager')?.getComponent(LootProgressionSettings)
            ?? null;
        LootProgression.settings = found;
        return found;
    }
}

export function pickWeightedIndex(weights: readonly number[]) {
    const total = weights.reduce((sum, weight) => sum + Math.max(0, weight), 0);
    if (total <= 0) {
        return -1;
    }

    let roll = Math.random() * total;
    for (let index = 0; index < weights.length; index++) {
        roll -= Math.max(0, weights[index]);
        if (roll <= 0) {
            return index;
        }
    }

    return weights.length - 1;
}

export function pickWeightedCategory(
    weights: Record<ItemCategory, number>,
): ItemCategory | null {
    const list = ITEM_CATEGORIES.map((category) => weights[category] ?? 0);
    const index = pickWeightedIndex(list);
    return index >= 0 ? ITEM_CATEGORIES[index] : null;
}
