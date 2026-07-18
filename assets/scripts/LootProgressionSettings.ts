import { _decorator, CCFloat, CCInteger, Component } from 'cc';
import type { ItemValue } from './ItemDatabase';
import { LootProgression, type LootPhaseWeights } from './LootProgression';

const { ccclass, property } = _decorator;

@ccclass('LootProgressionSettings')
export class LootProgressionSettings extends Component {
    @property({
        type: [CCFloat],
        displayName: 'Distance Phase Thresholds',
        tooltip: 'Пороги дистанции забега для фаз лута (юниты прокрутки)',
    })
    distancePhaseThresholds: number[] = [0, 2500, 6000, 12000];

    @property({
        type: [CCFloat],
        displayName: 'Sales Phase Thresholds',
        tooltip: 'Пороги суммарных продаж за забег для ускорения фазы',
    })
    salesPhaseThresholds: number[] = [0, 800, 2500, 6000];

    @property({
        type: CCInteger,
        displayName: 'Max Sales Phase Bonus',
        tooltip: 'На сколько фаз продажи могут обогнать дистанцию',
        min: 0,
        max: 3,
    })
    maxSalesPhaseBonus = 2;

    @property({
        type: CCFloat,
        displayName: 'Height Mid Offset',
        tooltip: 'Насколько выше игрока начинается mid-линия лута',
        min: 0,
    })
    heightMidOffset = 120;

    @property({
        type: CCFloat,
        displayName: 'Height High Offset',
        tooltip: 'Насколько выше игрока начинается high-линия лута',
        min: 0,
    })
    heightHighOffset = 250;

    @property({
        type: CCFloat,
        displayName: 'Equal Category Weight',
        tooltip: 'Вес tech/clothing/food/media',
        min: 0,
    })
    equalCategoryWeight = 22;

    @property({
        type: CCFloat,
        displayName: 'Jewelry Category Weight',
        tooltip: 'Вес jewelry (чуть ниже остальных)',
        min: 0,
    })
    jewelryCategoryWeight = 18;

    @property({
        type: CCFloat,
        displayName: 'Single Sell Multiplier',
        tooltip: 'Доля цены при продаже синглов (F3)',
        min: 0.05,
        max: 1,
    })
    singleSellMultiplier = 0.4;

    @property({
        type: CCFloat,
        displayName: 'Triple Bonus Multiplier',
        tooltip: 'Бонус тройки = groupBase * этот множитель',
        min: 0,
    })
    tripleBonusMultiplier = 2;

    @property({ type: CCFloat, group: { name: 'Phase 0 Weights', id: 'phase0' }, displayName: 'Cheap' })
    phase0Cheap = 70;
    @property({ type: CCFloat, group: { name: 'Phase 0 Weights', id: 'phase0' }, displayName: 'Normal' })
    phase0Normal = 25;
    @property({ type: CCFloat, group: { name: 'Phase 0 Weights', id: 'phase0' }, displayName: 'Expensive' })
    phase0Expensive = 5;
    @property({ type: CCFloat, group: { name: 'Phase 0 Weights', id: 'phase0' }, displayName: 'Rare' })
    phase0Rare = 0;
    @property({ type: CCFloat, group: { name: 'Phase 0 Weights', id: 'phase0' }, displayName: 'Luxury' })
    phase0Luxury = 0;
    @property({ type: CCFloat, group: { name: 'Phase 0 Weights', id: 'phase0' }, displayName: 'Dangerous' })
    phase0Dangerous = 0;

    @property({ type: CCFloat, group: { name: 'Phase 1 Weights', id: 'phase1' }, displayName: 'Cheap' })
    phase1Cheap = 45;
    @property({ type: CCFloat, group: { name: 'Phase 1 Weights', id: 'phase1' }, displayName: 'Normal' })
    phase1Normal = 40;
    @property({ type: CCFloat, group: { name: 'Phase 1 Weights', id: 'phase1' }, displayName: 'Expensive' })
    phase1Expensive = 12;
    @property({ type: CCFloat, group: { name: 'Phase 1 Weights', id: 'phase1' }, displayName: 'Rare' })
    phase1Rare = 2;
    @property({ type: CCFloat, group: { name: 'Phase 1 Weights', id: 'phase1' }, displayName: 'Luxury' })
    phase1Luxury = 1;
    @property({ type: CCFloat, group: { name: 'Phase 1 Weights', id: 'phase1' }, displayName: 'Dangerous' })
    phase1Dangerous = 0;

    @property({ type: CCFloat, group: { name: 'Phase 2 Weights', id: 'phase2' }, displayName: 'Cheap' })
    phase2Cheap = 30;
    @property({ type: CCFloat, group: { name: 'Phase 2 Weights', id: 'phase2' }, displayName: 'Normal' })
    phase2Normal = 35;
    @property({ type: CCFloat, group: { name: 'Phase 2 Weights', id: 'phase2' }, displayName: 'Expensive' })
    phase2Expensive = 25;
    @property({ type: CCFloat, group: { name: 'Phase 2 Weights', id: 'phase2' }, displayName: 'Rare' })
    phase2Rare = 5;
    @property({ type: CCFloat, group: { name: 'Phase 2 Weights', id: 'phase2' }, displayName: 'Luxury' })
    phase2Luxury = 4;
    @property({ type: CCFloat, group: { name: 'Phase 2 Weights', id: 'phase2' }, displayName: 'Dangerous' })
    phase2Dangerous = 1;

    @property({ type: CCFloat, group: { name: 'Phase 3 Weights', id: 'phase3' }, displayName: 'Cheap' })
    phase3Cheap = 20;
    @property({ type: CCFloat, group: { name: 'Phase 3 Weights', id: 'phase3' }, displayName: 'Normal' })
    phase3Normal = 30;
    @property({ type: CCFloat, group: { name: 'Phase 3 Weights', id: 'phase3' }, displayName: 'Expensive' })
    phase3Expensive = 28;
    @property({ type: CCFloat, group: { name: 'Phase 3 Weights', id: 'phase3' }, displayName: 'Rare' })
    phase3Rare = 10;
    @property({ type: CCFloat, group: { name: 'Phase 3 Weights', id: 'phase3' }, displayName: 'Luxury' })
    phase3Luxury = 8;
    @property({ type: CCFloat, group: { name: 'Phase 3 Weights', id: 'phase3' }, displayName: 'Dangerous' })
    phase3Dangerous = 4;

    onLoad() {
        LootProgression.registerSettings(this);
    }

    onDestroy() {
        LootProgression.registerSettings(null);
    }

    public buildPhaseWeightsTable(): LootPhaseWeights[] {
        return [
            this.buildPhaseWeights(0),
            this.buildPhaseWeights(1),
            this.buildPhaseWeights(2),
            this.buildPhaseWeights(3),
        ];
    }

    private buildPhaseWeights(phase: number): LootPhaseWeights {
        const read = (value: ItemValue): number => {
            switch (phase) {
                case 0:
                    return this.readPhase0(value);
                case 1:
                    return this.readPhase1(value);
                case 2:
                    return this.readPhase2(value);
                default:
                    return this.readPhase3(value);
            }
        };

        return {
            cheap: Math.max(0, read('cheap')),
            normal: Math.max(0, read('normal')),
            expensive: Math.max(0, read('expensive')),
            rare: Math.max(0, read('rare')),
            luxury: Math.max(0, read('luxury')),
            dangerous: Math.max(0, read('dangerous')),
        };
    }

    private readPhase0(value: ItemValue) {
        switch (value) {
            case 'cheap': return this.phase0Cheap;
            case 'normal': return this.phase0Normal;
            case 'expensive': return this.phase0Expensive;
            case 'rare': return this.phase0Rare;
            case 'luxury': return this.phase0Luxury;
            case 'dangerous': return this.phase0Dangerous;
        }
    }

    private readPhase1(value: ItemValue) {
        switch (value) {
            case 'cheap': return this.phase1Cheap;
            case 'normal': return this.phase1Normal;
            case 'expensive': return this.phase1Expensive;
            case 'rare': return this.phase1Rare;
            case 'luxury': return this.phase1Luxury;
            case 'dangerous': return this.phase1Dangerous;
        }
    }

    private readPhase2(value: ItemValue) {
        switch (value) {
            case 'cheap': return this.phase2Cheap;
            case 'normal': return this.phase2Normal;
            case 'expensive': return this.phase2Expensive;
            case 'rare': return this.phase2Rare;
            case 'luxury': return this.phase2Luxury;
            case 'dangerous': return this.phase2Dangerous;
        }
    }

    private readPhase3(value: ItemValue) {
        switch (value) {
            case 'cheap': return this.phase3Cheap;
            case 'normal': return this.phase3Normal;
            case 'expensive': return this.phase3Expensive;
            case 'rare': return this.phase3Rare;
            case 'luxury': return this.phase3Luxury;
            case 'dangerous': return this.phase3Dangerous;
        }
    }
}
