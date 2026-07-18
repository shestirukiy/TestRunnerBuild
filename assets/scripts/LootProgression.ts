import { find } from 'cc';
import type { ItemCategory, ItemValue } from './ItemDatabase';
import { ITEM_CATEGORIES, ITEM_VALUES } from './ItemDatabase';
import { LootProgressionSettings } from './LootProgressionSettings';

export type LootHeightBand = 'low' | 'mid' | 'high';

export type LootPhaseWeights = Record<ItemValue, number>;

const DEFAULT_PHASE_WEIGHTS: LootPhaseWeights[] = [
    { cheap: 70, normal: 25, expensive: 5, rare: 0, luxury: 0, dangerous: 0 },
    { cheap: 45, normal: 40, expensive: 12, rare: 2, luxury: 1, dangerous: 0 },
    { cheap: 30, normal: 35, expensive: 25, rare: 5, luxury: 4, dangerous: 1 },
    { cheap: 20, normal: 30, expensive: 28, rare: 10, luxury: 8, dangerous: 4 },
];

const DEFAULT_DISTANCE_THRESHOLDS = [0, 2500, 6000, 12000];
const DEFAULT_SALES_THRESHOLDS = [0, 800, 2500, 6000];
const DEFAULT_CATEGORY_WEIGHT = 22;
const DEFAULT_JEWELRY_WEIGHT = 18;

export class LootProgression {
    private static runDistance = 0;
    private static totalSold = 0;
    private static settings: LootProgressionSettings | null = null;

    public static registerSettings(settings: LootProgressionSettings | null) {
        LootProgression.settings = settings;
    }

    public static reset() {
        LootProgression.runDistance = 0;
        LootProgression.totalSold = 0;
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

    public static getValueWeights(heightBand: LootHeightBand = 'low'): LootPhaseWeights {
        const phase = LootProgression.getPhase();
        const table = LootProgression.getPhaseWeightsTable();
        const base = { ...(table[phase] ?? table[0] ?? DEFAULT_PHASE_WEIGHTS[0]) };
        return LootProgression.applyHeightBias(base, heightBand);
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

    public static resolveHeightBand(worldY: number): LootHeightBand {
        const settings = LootProgression.resolveSettings();
        const midOffset = settings?.heightMidOffset ?? 120;
        const highOffset = settings?.heightHighOffset ?? 250;
        const referenceY = LootProgression.getHeightReferenceY();
        const deltaY = worldY - referenceY;

        if (deltaY >= highOffset) {
            return 'high';
        }

        if (deltaY >= midOffset) {
            return 'mid';
        }

        return 'low';
    }

    private static getHeightReferenceY() {
        const player = find('Canvas/Player') ?? find('Player');
        if (player?.isValid) {
            return player.worldPosition.y;
        }

        return 0;
    }

    private static applyHeightBias(
        weights: LootPhaseWeights,
        heightBand: LootHeightBand,
    ): LootPhaseWeights {
        const next = { ...weights };

        if (heightBand === 'low') {
            next.cheap *= 1.35;
            next.normal *= 1.1;
            next.expensive *= 0.55;
            next.rare *= 0.25;
            next.luxury *= 0.1;
            next.dangerous *= 0.1;
        } else if (heightBand === 'mid') {
            next.cheap *= 0.75;
            next.normal *= 1.15;
            next.expensive *= 1.35;
            next.rare *= 1.1;
            next.luxury *= 0.7;
            next.dangerous *= 0.5;
        } else {
            next.cheap *= 0.25;
            next.normal *= 0.55;
            next.expensive *= 1.2;
            next.rare *= 1.6;
            next.luxury *= 2.2;
            next.dangerous *= 1.8;
        }

        for (const value of ITEM_VALUES) {
            next[value] = Math.max(0, next[value]);
        }

        return next;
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
