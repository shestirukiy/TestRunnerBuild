import { _decorator, CCFloat, CCInteger, Component, Node, Vec3, find } from 'cc';
import { GameTime } from './GameTime';
import { InventoryPanel } from './inventory/InventoryPanel';
import { InventoryStore } from './inventory/InventoryStore';
import { LootProgression } from './LootProgression';
import { LootProgressionSettings } from './LootProgressionSettings';
import { Player } from './Player';
import { LevelGenerator } from './LevelGenerator';
import { ScoreManager } from './ScoreManager';

const { ccclass, property } = _decorator;

export type PlayerRuntimeTuning = {
    speedX: number;
    jumpHeight: number;
    minJumpHeight: number;
    jumpHoldTime: number;
    Money: number;
};

export const JUMP_UPGRADE_MAX = 4;

@ccclass('GameManager')
export class GameManager extends Component {
    public static instance: GameManager | null = null;
    public static gameStarted: boolean = false;
    public static isGamePaused: boolean = true;
    public static playerRuntimeTuning: PlayerRuntimeTuning | null = null;

    public static jumpUpgradeLevel = 0;
    public static inventoryUpgradeLevel = 0;
    public static watermelonPurchaseLevel = 0;
    public static bribeLevel = 0;
    public static carPurchased = false;

    @property({
        type: CCInteger,
        group: 'Run Upgrades (Inspector Test)',
        displayName: 'Jump Upgrade Level',
        tooltip: 'Уровень прыжка на старте забега (только это поле!): 0 — базовый, 1 — выше, 2 — двойной, 3 — парение, 4 — тройной. Не на Player.',
        min: 0,
        max: JUMP_UPGRADE_MAX,
    })
    jumpUpgradeLevelStart = 0;

    @property({
        type: CCInteger,
        group: 'Run Upgrades (Inspector Test)',
        displayName: 'Inventory Upgrade Level',
        tooltip: 'Сколько доп. ячеек добавить к Cell Count на старте. Для теста не ограничивается Max Inventory Upgrades',
        min: 0,
    })
    inventoryUpgradeLevelStart = 0;

    @property({
        type: CCInteger,
        group: 'Run Upgrades (Inspector Test)',
        displayName: 'Watermelon Purchase Level',
        tooltip: 'Сколько арбузов уже «куплено» на старте забега (для теста прогрессии цены)',
        min: 0,
    })
    watermelonPurchaseLevelStart = 0;

    @property({
        type: CCInteger,
        group: 'Run Upgrades (Inspector Test)',
        displayName: 'Max Inventory Upgrades',
        tooltip: 'Максимум доп. ячеек за один забег',
        min: 0,
    })
    maxInventoryUpgradeLevel = 4;

    @property({
        type: [CCInteger],
        group: 'Run Upgrades (Inspector Test)',
        displayName: 'Jump Upgrade Prices',
        tooltip: 'Цена покупки уровней 1, 2, 3 и 4',
    })
    jumpUpgradePrices: number[] = [500, 1500, 4000, 8000];

    @property({
        type: [CCInteger],
        group: 'Run Upgrades (Inspector Test)',
        displayName: 'Inventory Upgrade Prices',
        tooltip: 'Цена каждой доп. ячейки по порядку',
    })
    inventoryUpgradePrices: number[] = [450, 900, 1800, 3600, 7200, 14400];

    @property({
        type: [CCInteger],
        group: 'Run Upgrades (Inspector Test)',
        displayName: 'Watermelon Prices',
        tooltip: 'Цена каждой покупки арбуза по порядку. После последней — повторяется финальная цена',
    })
    watermelonPrices: number[] = [750, 1500, 3000, 6000, 12000, 24000];

    @property({
        type: CCInteger,
        group: 'Run Upgrades (Inspector Test)',
        displayName: 'Car Price',
        tooltip: 'Единственная цена покупки автомобиля у продавца. После покупки — победа в игре',
        min: 0,
    })
    carPrice = 60000;

    @property({
        type: [CCInteger],
        group: { name: 'Police Bribe', id: 'policeBribe' },
        displayName: 'Bribe Prices',
        tooltip: 'Лестница взяток. После последней ступени цена растёт × Growth Factor бесконечно.',
    })
    bribePrices: number[] = [2000, 4000, 8000, 15000, 25000, 40000];

    @property({
        type: CCFloat,
        group: { name: 'Police Bribe', id: 'policeBribe' },
        displayName: 'Bribe Growth Factor',
        tooltip: 'Множитель после конца массива Bribe Prices (2 = удвоение каждый раз)',
        min: 1.1,
    })
    bribeGrowthFactor = 2;

    @property({
        type: CCInteger,
        group: { name: 'Police Bribe', id: 'policeBribe' },
        displayName: 'Bribe Level Start',
        tooltip: 'Стартовый уровень взятки для теста в инспекторе',
        min: 0,
    })
    bribeLevelStart = 0;

    @property({
        type: CCInteger,
        group: 'Run Upgrades (Inspector Test)',
        displayName: 'Starting Money',
        tooltip: 'Сколько денег у игрока на старте забега',
        min: 0,
    })
    startingMoney = 0;

    @property({
        group: { name: 'Sale Speed Boost', id: 'saleSpeedBoost' },
        displayName: 'Enabled',
        tooltip: 'Временное ускорение при бонусе парной продажи (тройка+)',
    })
    saleSpeedBoostEnabled = true;

    @property({
        type: CCFloat,
        group: { name: 'Sale Speed Boost', id: 'saleSpeedBoost' },
        displayName: 'Base Multiplier',
        tooltip: 'Множитель скорости за сет из Min Group Size предметов',
        min: 1,
    })
    saleSpeedBoostBaseMultiplier = 1.25;

    @property({
        type: CCFloat,
        group: { name: 'Sale Speed Boost', id: 'saleSpeedBoost' },
        displayName: 'Extra Item Bonus',
        tooltip: 'Добавка к множителю за каждый предмет сверх минимума (4-й, 5-й...)',
        min: 0,
    })
    saleSpeedBoostExtraItemBonus = 0.08;

    @property({
        type: CCFloat,
        group: { name: 'Sale Speed Boost', id: 'saleSpeedBoost' },
        displayName: 'Max Multiplier',
        tooltip: 'Потолок множителя скорости',
        min: 1,
    })
    saleSpeedBoostMaxMultiplier = 1.55;

    @property({
        type: CCFloat,
        group: { name: 'Sale Speed Boost', id: 'saleSpeedBoost' },
        displayName: 'Base Duration',
        tooltip: 'Длительность буста в секундах',
        min: 0.1,
    })
    saleSpeedBoostBaseDuration = 2;

    @property({
        type: CCFloat,
        group: { name: 'Sale Speed Boost', id: 'saleSpeedBoost' },
        displayName: 'Extra Group Duration',
        tooltip: 'Сколько секунд добавить к длительности за каждую доп. тройку в той же продаже',
        min: 0,
    })
    saleSpeedBoostExtraGroupDuration = 0.5;

    @property({
        type: CCInteger,
        group: { name: 'Sale Speed Boost', id: 'saleSpeedBoost' },
        displayName: 'Min Group Size',
        tooltip: 'Минимальный размер сета для буста',
        min: 3,
    })
    saleSpeedBoostMinGroupSize = 3;

    private playerNode: Node | null = null;
    private levelChunkTargets: Node[] = [];
    private readonly levelChunkNamePrefix = 'LevelChunk_';
    private lastSyncedAnimationScale = 1;

    onLoad() {
        GameManager.instance = this;
        if (!this.getComponent(LootProgressionSettings)) {
            this.addComponent(LootProgressionSettings);
        }
        LootProgression.registerSettings(this.getComponent(LootProgressionSettings));
        this.syncInspectorUpgradeLevels();
    }

    onDestroy() {
        if (GameManager.instance === this) {
            GameManager.instance = null;
        }
    }

    start() {
        this.refreshChunkTargets();
        this.applyRunUpgradesDeferred();
    }

    update(deltaTime: number) {
        this.syncAnimationTimeScale();
        if (!GameManager.gameStarted || GameManager.isGamePaused) return;

        this.refreshChunkTargets();

        const player = this.getPlayerComponent();
        if (!player) return;

        const scrollSpeed = player.speedX;
        if (scrollSpeed === 0) return;

        const offset = -scrollSpeed * GameTime.delta(deltaTime);
        LootProgression.addDistance(Math.abs(offset));
        for (const target of this.levelChunkTargets) {
            if (!target || !target.isValid) continue;
            if (target === this.node) continue;

            const pos = target.position;
            target.setPosition(new Vec3(pos.x + offset, pos.y, pos.z));
        }
    }

    public syncInspectorUpgradeLevels() {
        GameManager.jumpUpgradeLevel = this.clampJumpLevel(this.jumpUpgradeLevelStart);
        GameManager.inventoryUpgradeLevel = Math.max(0, Math.floor(this.inventoryUpgradeLevelStart));
        GameManager.watermelonPurchaseLevel = Math.max(0, Math.floor(this.watermelonPurchaseLevelStart));
        GameManager.bribeLevel = Math.max(0, Math.floor(this.bribeLevelStart));
    }

    public applyRunUpgrades() {
        const player = GameManager.getPlayer();
        if (player) {
            player.syncJumpUpgradeFromSource();
        }

        InventoryPanel.getInstance()?.applyInventoryUpgradeLevel(GameManager.inventoryUpgradeLevel);
    }

    private applyRunUpgradesDeferred() {
        this.scheduleOnce(() => {
            this.applyRunUpgrades();
        }, 0);
    }

    public static getJumpUpgradeLevel() {
        return GameManager.jumpUpgradeLevel;
    }

    public static getInventoryUpgradeLevel() {
        return GameManager.inventoryUpgradeLevel;
    }

    public static getWatermelonPurchaseLevel() {
        return GameManager.watermelonPurchaseLevel;
    }

    public static getBribeLevel() {
        return GameManager.bribeLevel;
    }

    public getNextBribePrice(): number {
        return this.resolveEscalatingPrice(
            this.bribePrices,
            GameManager.bribeLevel,
            this.bribeGrowthFactor,
        );
    }

    public canPayBribe(): boolean {
        const price = this.getNextBribePrice();
        return price > 0 && ScoreManager.instance?.canAfford(price) === true;
    }

    /** Списать взятку и поднять уровень. Инвентарь чистит вызывающий (оверлей). */
    public tryPayBribe(): boolean {
        const price = this.getNextBribePrice();
        if (price <= 0 || !ScoreManager.instance?.spend(price)) {
            return false;
        }

        GameManager.bribeLevel += 1;
        return true;
    }

    public confiscateAllInventory() {
        InventoryStore.clear();
        void InventoryPanel.getInstance()?.forceResyncFromStoreAsync();
    }

    public getNextJumpUpgradePrice(): number {
        return this.resolvePrice(this.jumpUpgradePrices, GameManager.jumpUpgradeLevel);
    }

    public getNextInventoryUpgradePrice(): number {
        return this.resolvePrice(this.inventoryUpgradePrices, GameManager.inventoryUpgradeLevel);
    }

    public canBuyJumpUpgrade(): boolean {
        return GameManager.jumpUpgradeLevel < JUMP_UPGRADE_MAX
            && ScoreManager.instance?.canAfford(this.getNextJumpUpgradePrice()) === true;
    }

    public canBuyInventoryUpgrade(): boolean {
        return GameManager.inventoryUpgradeLevel < this.maxInventoryUpgradeLevel
            && ScoreManager.instance?.canAfford(this.getNextInventoryUpgradePrice()) === true;
    }

    public getWatermelonPrice(): number {
        return this.resolvePrice(this.watermelonPrices, GameManager.watermelonPurchaseLevel);
    }

    public getCarPrice(): number {
        return Math.max(0, Math.floor(this.carPrice));
    }

    public canBuyCar(): boolean {
        return !GameManager.carPurchased
            && this.getCarPrice() > 0
            && ScoreManager.instance?.canAfford(this.getCarPrice()) === true;
    }

    public canBuyWatermelon(): boolean {
        return this.getWatermelonPrice() > 0
            && ScoreManager.instance?.canAfford(this.getWatermelonPrice()) === true;
    }

    public tryBuyWatermelon(): boolean {
        const price = this.getWatermelonPrice();
        if (price <= 0 || !ScoreManager.instance?.spend(price)) {
            return false;
        }

        GameManager.watermelonPurchaseLevel += 1;
        return true;
    }

    public tryBuyCar(): boolean {
        if (GameManager.carPurchased) {
            return false;
        }

        const price = this.getCarPrice();
        if (price <= 0 || !ScoreManager.instance?.spend(price)) {
            return false;
        }

        GameManager.carPurchased = true;
        return true;
    }

    public canPurchaseOffer(offer: 'jump' | 'inventory' | 'watermelon' | 'car'): boolean {
        if (offer === 'car') {
            return this.canBuyCar();
        }

        if (offer === 'watermelon') {
            return this.canBuyWatermelon();
        }

        return offer === 'jump'
            ? this.canBuyJumpUpgrade()
            : this.canBuyInventoryUpgrade();
    }

    public tryBuyJumpUpgrade(): boolean {
        if (GameManager.jumpUpgradeLevel >= JUMP_UPGRADE_MAX) {
            return false;
        }

        const price = this.getNextJumpUpgradePrice();
        if (!ScoreManager.instance?.spend(price)) {
            return false;
        }

        GameManager.jumpUpgradeLevel += 1;
        GameManager.getPlayer()?.syncJumpUpgradeFromSource();
        return true;
    }

    public tryBuyInventoryUpgrade(): boolean {
        if (GameManager.inventoryUpgradeLevel >= this.maxInventoryUpgradeLevel) {
            return false;
        }

        const price = this.getNextInventoryUpgradePrice();
        if (!ScoreManager.instance?.spend(price)) {
            return false;
        }

        GameManager.inventoryUpgradeLevel += 1;
        InventoryPanel.getInstance()?.applyInventoryUpgradeLevel(GameManager.inventoryUpgradeLevel, true);
        return true;
    }

    public static resetRunProgression() {
        // Statics survive loadScene — always clear first, then apply inspector start values.
        GameManager.jumpUpgradeLevel = 0;
        GameManager.inventoryUpgradeLevel = 0;
        GameManager.watermelonPurchaseLevel = 0;
        GameManager.bribeLevel = 0;
        GameManager.carPurchased = false;
        GameManager.playerRuntimeTuning = null;

        const manager = GameManager.getInstance();
        if (!manager?.isValid) {
            return;
        }

        manager.syncInspectorUpgradeLevels();
    }

    public beginRun() {
        LootProgression.reset();
        this.syncInspectorUpgradeLevels();
        this.applyRunUpgrades();
        this.applyStartingMoney();
    }

    public applyStartingMoney() {
        ScoreManager.instance?.setScore(this.startingMoney);
    }

    public resolveSaleSpeedBoost(groupSize: number): { multiplier: number; duration: number } | null {
        if (!this.saleSpeedBoostEnabled) {
            return null;
        }

        const minSize = Math.max(3, Math.floor(this.saleSpeedBoostMinGroupSize));
        const size = Math.floor(groupSize);
        if (size < minSize) {
            return null;
        }

        const extraItems = Math.max(0, size - minSize);
        const rawMult = this.saleSpeedBoostBaseMultiplier + extraItems * this.saleSpeedBoostExtraItemBonus;
        const multiplier = Math.min(
            Math.max(1, this.saleSpeedBoostMaxMultiplier),
            Math.max(1, rawMult),
        );
        const duration = Math.max(0.1, this.saleSpeedBoostBaseDuration);

        return { multiplier, duration };
    }

    public getSaleSpeedBoostExtraGroupDuration() {
        return Math.max(0, this.saleSpeedBoostExtraGroupDuration);
    }

    public static resetGameState() {
        GameManager.gameStarted = false;
        GameManager.isGamePaused = true;
        GameTime.reset();
        InventoryStore.clear();
        LootProgression.reset();
        GameManager.resetRunProgression();
        GameManager.getInstance()?.applyStartingMoney();
        GameManager.getPlayer()?.syncJumpUpgradeFromSource();
        GameManager.getPlayer()?.clearSaleSpeedBoost();
        GameManager.getPlayer()?.clearSpeedPenaltyState();
    }

    public static getInstance(): GameManager | null {
        if (GameManager.instance?.isValid) {
            return GameManager.instance;
        }

        return find('Canvas/GameManager')?.getComponent(GameManager)
            ?? find('GameManager')?.getComponent(GameManager)
            ?? null;
    }

    private resolvePrice(prices: readonly number[], level: number) {
        if (!prices.length) {
            return 0;
        }

        const index = Math.max(0, Math.min(prices.length - 1, level));
        return Math.max(0, Math.floor(prices[index] ?? 0));
    }

    /** Ступени из массива, затем бесконечный рост × growthFactor (как mid/late «1024»). */
    private resolveEscalatingPrice(prices: readonly number[], level: number, growthFactor: number) {
        if (!prices.length) {
            return 0;
        }

        const safeLevel = Math.max(0, Math.floor(level));
        if (safeLevel < prices.length) {
            return Math.max(0, Math.floor(prices[safeLevel] ?? 0));
        }

        let price = Math.max(0, Math.floor(prices[prices.length - 1] ?? 0));
        const factor = Math.max(1.1, growthFactor);
        for (let step = prices.length; step <= safeLevel; step += 1) {
            price = Math.max(0, Math.floor(price * factor));
        }

        return price;
    }

    private clampJumpLevel(level: number) {
        return Math.max(0, Math.min(JUMP_UPGRADE_MAX, Math.floor(level)));
    }

    private syncAnimationTimeScale() {
        const timeScale = GameTime.scale;
        if (timeScale === 1 && this.lastSyncedAnimationScale === 1) {
            this.getPlayerComponent()?.syncLocomotionAnimationSpeed();
            return;
        }

        GameTime.syncAnimationsUnder(find('Canvas'));
        this.lastSyncedAnimationScale = timeScale;
        this.getPlayerComponent()?.syncLocomotionAnimationSpeed();
    }

    private getPlayerComponent() {
        const playerNode = this.playerNode || find('Canvas/Player');
        this.playerNode = playerNode || null;
        return this.playerNode?.getComponent(Player) ?? null;
    }

    public static getPlayer() {
        return find('Canvas/Player')?.getComponent(Player) ?? null;
    }

    private refreshChunkTargets() {
        const generator = LevelGenerator.getInstance();
        if (generator) {
            const targets = [
                ...generator.getGameplayScrollTargets(),
                ...generator.getBackgroundScrollTargets(),
            ];

            if (targets.length > 0) {
                this.levelChunkTargets = targets;
                return;
            }
        }

        const canvas = find('Canvas');
        if (!canvas) return;

        const chunks: Node[] = [];
        const visit = (node: Node) => {
            if (node.name.startsWith(this.levelChunkNamePrefix)) {
                chunks.push(node);
                return;
            }

            for (const child of node.children) {
                visit(child);
            }
        };

        visit(canvas);
        this.levelChunkTargets = chunks;
    }
}
