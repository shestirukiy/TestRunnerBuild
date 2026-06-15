import { _decorator, CCInteger, Color, Component, TextAsset, find } from 'cc';
import { ItemDatabase } from './ItemDatabase';
import type { ItemValue } from './ItemDatabase';

const { ccclass, property } = _decorator;

@ccclass('ItemDatabaseSettings')
export class ItemDatabaseSettings extends Component {
    public static instance: ItemDatabaseSettings | null = null;

    @property({ type: TextAsset, displayName: 'Item Database CSV' })
    itemDatabaseCsv: TextAsset | null = null;

    @property({ type: Color, displayName: 'Cheap Outline Color' })
    cheapOutlineColor = new Color(255, 255, 255, 255);

    @property({ type: CCInteger, displayName: 'Cheap Drop Weight', min: 0 })
    cheapDropWeight = 40;

    @property({ type: Color, displayName: 'Normal Outline Color' })
    normalOutlineColor = new Color(64, 255, 106, 255);

    @property({ type: CCInteger, displayName: 'Normal Drop Weight', min: 0 })
    normalDropWeight = 30;

    @property({ type: Color, displayName: 'Expensive Outline Color' })
    expensiveOutlineColor = new Color(59, 167, 255, 255);

    @property({ type: CCInteger, displayName: 'Expensive Drop Weight', min: 0 })
    expensiveDropWeight = 15;

    @property({ type: Color, displayName: 'Rare Outline Color' })
    rareOutlineColor = new Color(180, 92, 255, 255);

    @property({ type: CCInteger, displayName: 'Rare Drop Weight', min: 0 })
    rareDropWeight = 10;

    @property({ type: Color, displayName: 'Luxury Outline Color' })
    luxuryOutlineColor = new Color(255, 210, 60, 255);

    @property({ type: CCInteger, displayName: 'Luxury Drop Weight', min: 0 })
    luxuryDropWeight = 3;

    @property({ type: Color, displayName: 'Dangerous Outline Color' })
    dangerousOutlineColor = new Color(255, 52, 52, 255);

    @property({ type: CCInteger, displayName: 'Dangerous Drop Weight', min: 0 })
    dangerousDropWeight = 2;

    onLoad() {
        ItemDatabaseSettings.instance = this;
        ItemDatabase.registerOutlineColorResolver((value) => this.getOutlineColor(value));
        ItemDatabase.registerValueWeightResolver((value) => this.getDropWeight(value));
        this.registerCsvDatabase();
    }

    onValidate() {
        ItemDatabase.registerOutlineColorResolver((value) => this.getOutlineColor(value));
        ItemDatabase.registerValueWeightResolver((value) => this.getDropWeight(value));
        this.registerCsvDatabase();
    }

    onDestroy() {
        if (ItemDatabaseSettings.instance === this) {
            ItemDatabaseSettings.instance = null;
            ItemDatabase.registerOutlineColorResolver(null);
            ItemDatabase.registerValueWeightResolver(null);
        }
    }

    public static getInstance(): ItemDatabaseSettings | null {
        if (ItemDatabaseSettings.instance && ItemDatabaseSettings.instance.isValid) {
            return ItemDatabaseSettings.instance;
        }

        const gameManagerNode = find('Canvas/GameManager') ?? find('GameManager');
        ItemDatabaseSettings.instance = gameManagerNode?.getComponent(ItemDatabaseSettings)
            ?? find('Canvas')?.getComponentInChildren(ItemDatabaseSettings)
            ?? null;
        return ItemDatabaseSettings.instance;
    }

    public getOutlineColor(value: ItemValue) {
        switch (value) {
            case 'cheap':
                return this.cheapOutlineColor.clone();
            case 'normal':
                return this.normalOutlineColor.clone();
            case 'expensive':
                return this.expensiveOutlineColor.clone();
            case 'rare':
                return this.rareOutlineColor.clone();
            case 'luxury':
                return this.luxuryOutlineColor.clone();
            case 'dangerous':
                return this.dangerousOutlineColor.clone();
        }
    }

    public getDropWeight(value: ItemValue) {
        switch (value) {
            case 'cheap':
                return Math.max(0, this.cheapDropWeight);
            case 'normal':
                return Math.max(0, this.normalDropWeight);
            case 'expensive':
                return Math.max(0, this.expensiveDropWeight);
            case 'rare':
                return Math.max(0, this.rareDropWeight);
            case 'luxury':
                return Math.max(0, this.luxuryDropWeight);
            case 'dangerous':
                return Math.max(0, this.dangerousDropWeight);
        }
    }

    private registerCsvDatabase() {
        const csvText = this.getCsvText();
        if (!csvText) return;

        ItemDatabase.registerRecordsFromCsv(csvText);
    }

    private getCsvText() {
        const csvAsset = this.itemDatabaseCsv;
        if (!csvAsset) return '';

        return csvAsset.text ?? '';
    }
}
