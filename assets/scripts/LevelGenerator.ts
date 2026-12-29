import { _decorator, CCInteger, Component, Node, Prefab, UITransform, Vec3, find, instantiate } from 'cc';
import type { ItemValue } from './ItemDatabase';
import { LootProgression } from './LootProgression';
import { TutorialController } from './TutorialController';
import { isSellerOfferAvailable, resolveSellerOfferFromPrefab } from './Seller';

const { ccclass, property } = _decorator;

export type EndlessChunkCategoryId = 'item' | 'money' | 'huckster' | 'seller';

const ENDLESS_CATEGORY_IDS: EndlessChunkCategoryId[] = [
    'item',
    'money',
    'huckster',
    'seller',
];

@ccclass('WeightedChunk')
export class WeightedChunk {
    @property({
        type: Prefab,
        displayName: 'Chunk',
        tooltip: 'Префаб чанка, который может выпадать в бесконечной части уровня',
    })
    prefab: Prefab | null = null;

    @property({
        displayName: 'Weight',
        tooltip: 'Чем больше вес, тем чаще этот чанк будет выпадать внутри своей категории',
    })
    weight = 1;
}

@ccclass('EndlessChunkCategoryConfig')
export class EndlessChunkCategoryConfig {
    @property({
        displayName: 'Weight',
        tooltip: 'Вес категории среди endless-чанков. 0 = категория выключена.',
        min: 0,
    })
    weight = 1;

    @property({
        type: [WeightedChunk],
        displayName: 'Chunks',
        tooltip: 'Префабы этой категории. Веса внутри влияют только на выбор внутри категории.',
    })
    chunks: WeightedChunk[] = [];

    @property({
        type: CCInteger,
        displayName: 'Pity After Chunks',
        tooltip: 'Если столько endless-чанков подряд без этой категории — следующий будет из неё (0 = выкл).',
        min: 0,
    })
    pityAfterChunks = 0;

    @property({
        type: CCInteger,
        displayName: 'Min Gap Chunks',
        tooltip: 'Минимум чанков между двумя появлениями этой категории (0 = выкл).',
        min: 0,
    })
    minGapChunks = 0;

    @property({
        displayName: 'Avoid Same In A Row',
        tooltip: 'Не ставить тот же префаб подряд, если в категории есть другой вариант.',
    })
    avoidSameInARow = false;
}

type CategoryRuntimeState = {
    chunksSinceLast: number;
    lastPrefab: Prefab | null;
};

function createCategoryConfig(
    weight: number,
    pityAfterChunks: number,
    minGapChunks: number,
    avoidSameInARow: boolean,
) {
    const config = new EndlessChunkCategoryConfig();
    config.weight = weight;
    config.pityAfterChunks = pityAfterChunks;
    config.minGapChunks = minGapChunks;
    config.avoidSameInARow = avoidSameInARow;
    return config;
}

@ccclass('LevelGenerator')
export class LevelGenerator extends Component {
    public static instance: LevelGenerator | null = null;

    @property({
        type: Node,
        displayName: 'Initial Chunk',
        tooltip: 'Стартовый gameplay chunk, который уже стоит в сцене',
    })
    private initialChunk: Node | null = null;

    @property({
        type: Node,
        displayName: 'Gameplay Container',
        tooltip: 'Куда складывать gameplay chunks: препятствия, лут, скупщики, продавцы и другие элементы карты',
    })
    private gameplayContainer: Node | null = null;

    @property({
        displayName: 'Spawn Buffer',
        tooltip: 'На каком расстоянии до правого края камеры должен появляться следующий чанк',
    })
    private spawnAheadDistance = 900;

    @property({
        displayName: 'Despawn Behind',
        tooltip: 'На каком расстоянии слева от камеры чанк можно удалить',
    })
    private despawnBehindDistance = 500;

    @property({
        type: [Prefab],
        displayName: 'Tutorial Chunks',
        tooltip: 'Список фиксированных чанков, которые идут в начале уровня',
    })
    private tutorialChunks: Prefab[] = [];

    @property({
        type: [Prefab],
        displayName: 'Mandatory Chunks',
        tooltip: 'Список чанков, которые должны появиться один раз после пролога',
    })
    private mandatoryChunks: Prefab[] = [];

    @property({
        type: EndlessChunkCategoryConfig,
        displayName: 'Item',
        tooltip: 'Чанки с предметами',
        group: { name: 'Endless Categories', id: 'endlessCategories' },
    })
    private itemCategory = createCategoryConfig(2.5, 4, 0, true);

    @property({
        type: EndlessChunkCategoryConfig,
        displayName: 'Money',
        tooltip: 'Чанки с деньгами',
        group: { name: 'Endless Categories', id: 'endlessCategories' },
    })
    private moneyCategory = createCategoryConfig(1.5, 5, 1, true);

    @property({
        type: EndlessChunkCategoryConfig,
        displayName: 'Huckster',
        tooltip: 'Чанки со скупщиками',
        group: { name: 'Endless Categories', id: 'endlessCategories' },
    })
    private hucksterCategory = createCategoryConfig(2, 8, 0, true);

    @property({
        type: EndlessChunkCategoryConfig,
        displayName: 'Seller',
        tooltip: 'Чанки с продавцами',
        group: { name: 'Endless Categories', id: 'endlessCategories' },
    })
    private sellerCategory = createCategoryConfig(1.5, 8, 2, true);

    @property({
        type: [WeightedChunk],
        displayName: 'Feature Chunks',
        tooltip: 'Параллельная лента: ямы, трамплины и др. Накладывается на gameplay, не вытесняет лут/NPC.',
        group: { name: 'Parallel Features', id: 'parallelFeatures' },
    })
    private featureChunks: WeightedChunk[] = [];

    @property({
        displayName: 'Feature Min Gap',
        tooltip: 'Минимум пустоты (world X) после фичи до следующей.',
        min: 0,
        group: { name: 'Parallel Features', id: 'parallelFeatures' },
    })
    private featureMinGap = 1800;

    @property({
        displayName: 'Feature Max Gap',
        tooltip: 'Максимум пустоты после фичи. Если ≤ Min Gap — всегда Min Gap.',
        min: 0,
        group: { name: 'Parallel Features', id: 'parallelFeatures' },
    })
    private featureMaxGap = 3600;

    @property({
        displayName: 'Feature First Spawn Delay',
        tooltip: 'Отступ от правого края экрана (+ spawn buffer) до первой фичи.',
        min: 0,
        group: { name: 'Parallel Features', id: 'parallelFeatures' },
    })
    private featureFirstSpawnDelay = 600;

    @property({
        displayName: 'Feature Avoid Same In A Row',
        tooltip: 'Не ставить тот же префаб подряд, если есть другой вариант.',
        group: { name: 'Parallel Features', id: 'parallelFeatures' },
    })
    private featureAvoidSameInARow = true;

    @property({
        type: Node,
        displayName: 'Feature Container',
        tooltip: 'Куда класть фичи параллельной ленты. Если пусто — тот же Gameplay Container.',
        group: { name: 'Parallel Features', id: 'parallelFeatures' },
    })
    private featureContainer: Node | null = null;

    @property({
        type: [Prefab],
        displayName: 'Background Chunks',
        tooltip: 'Повторяющиеся фоновые чанки. Они идут отдельным слоем и не влияют на gameplay chunks',
    })
    private backgroundChunks: Prefab[] = [];

    @property({
        type: Node,
        displayName: 'Initial Background Chunk',
        tooltip: 'Опциональный стартовый фоновый chunk в сцене. Если не назначен, первый фон будет создан из Background Chunks',
    })
    private initialBackgroundChunk: Node | null = null;

    @property({
        type: Node,
        displayName: 'Background Container',
        tooltip: 'Куда складывать фоновые чанки. Если не назначено, используется родитель текущих level chunks',
    })
    private backgroundContainer: Node | null = null;

    @property({
        type: Prefab,
        displayName: 'Fallback Chunk Prefab',
        tooltip: 'Запасной префаб, если список чанков пока не заполнен',
    })
    private fallbackChunkPrefab: Prefab | null = null;

    @property({
        displayName: 'Min Chunk Width',
        tooltip: 'Минимальная ширина чанка для стыковки. Нужна, если у префаба нет нормального UITransform (например Seller внутри чанка).',
    })
    private minChunkWidth = 1800;

    @property({
        type: Node,
        displayName: 'Loot Height L0',
        tooltip: 'Метка земли (cheap / мусор). Укажи ноду вручную.',
        group: { name: 'Loot Height Markers', id: 'lootHeightMarkers' },
    })
    private lootHeightL0: Node | null = null;

    @property({
        type: Node,
        displayName: 'Loot Height L1',
        tooltip: 'Метка высоты L1. Укажи ноду вручную.',
        group: { name: 'Loot Height Markers', id: 'lootHeightMarkers' },
    })
    private lootHeightL1: Node | null = null;

    @property({
        type: Node,
        displayName: 'Loot Height L2',
        tooltip: 'Метка высоты L2. Укажи ноду вручную.',
        group: { name: 'Loot Height Markers', id: 'lootHeightMarkers' },
    })
    private lootHeightL2: Node | null = null;

    @property({
        type: Node,
        displayName: 'Loot Height L3',
        tooltip: 'Метка высоты L3. Укажи ноду вручную.',
        group: { name: 'Loot Height Markers', id: 'lootHeightMarkers' },
    })
    private lootHeightL3: Node | null = null;

    @property({
        type: Node,
        displayName: 'Loot Height L4',
        tooltip: 'Метка высоты L4 (верх). Укажи ноду вручную.',
        group: { name: 'Loot Height Markers', id: 'lootHeightMarkers' },
    })
    private lootHeightL4: Node | null = null;

    private templateChunk: Node | null = null;
    private cameraNode: Node | null = null;
    private spawnedChunkCount = 0;
    private nextCloneIndex = 1;
    private spawnedBackgroundChunkCount = 0;
    private nextBackgroundCloneIndex = 1;
    private nextFeatureCloneIndex = 1;
    private activeGameplayChunks: Node[] = [];
    private activeBackgroundChunks: Node[] = [];
    private activeFeatureChunks: Node[] = [];
    private featureLaneInitialized = false;
    private featureLaneEmptyWarned = false;
    private nextFeatureSpawnX = 0;
    private lastFeaturePrefab: Prefab | null = null;
    private readonly categoryRuntime: Record<EndlessChunkCategoryId, CategoryRuntimeState> = {
        item: { chunksSinceLast: Number.POSITIVE_INFINITY, lastPrefab: null },
        money: { chunksSinceLast: Number.POSITIVE_INFINITY, lastPrefab: null },
        huckster: { chunksSinceLast: Number.POSITIVE_INFINITY, lastPrefab: null },
        seller: { chunksSinceLast: Number.POSITIVE_INFINITY, lastPrefab: null },
    };

    onLoad() {
        LevelGenerator.instance = this;
        this.initializeChunks();
    }

    onDestroy() {
        if (LevelGenerator.instance === this) {
            LevelGenerator.instance = null;
        }
    }

    public static getInstance() {
        if (LevelGenerator.instance?.isValid) {
            return LevelGenerator.instance;
        }

        return find('Canvas/LevelSystem')?.getComponent(LevelGenerator)
            ?? find('LevelSystem')?.getComponent(LevelGenerator)
            ?? null;
    }

    public spawnInGameplayChunk(prefab: Prefab, worldPosition: Vec3, nodeName?: string) {
        const chunk = this.findGameplayChunkAtWorldX(worldPosition.x);
        if (!chunk) {
            console.warn('[LevelGenerator] No gameplay chunk found for obstacle spawn.');
            return null;
        }

        const instance = instantiate(prefab);
        if (nodeName) {
            instance.name = nodeName;
        }

        instance.setParent(chunk);
        instance.setWorldPosition(worldPosition);
        return instance;
    }

    /** World Y метки для тира предмета. Только из ссылок в инспекторе, без поиска по имени. */
    public getLootWorldYForValue(value: ItemValue): number | null {
        const preferred = LootProgression.getHeightLaneForValue(value);
        // Если верхней метки нет (часто L4 ещё не назначен) — берём ближайшую ниже.
        for (let lane = preferred; lane >= 0; lane -= 1) {
            const marker = this.getAssignedLootHeightMarker(lane);
            if (marker) {
                return marker.worldPosition.y;
            }
        }

        return null;
    }

    private getAssignedLootHeightMarker(lane: number): Node | null {
        const markers = [
            this.lootHeightL0,
            this.lootHeightL1,
            this.lootHeightL2,
            this.lootHeightL3,
            this.lootHeightL4,
        ];
        const marker = markers[lane];
        return marker?.isValid ? marker : null;
    }

    public getGameplayScrollTargets() {
        const container = this.resolveGameplayContainer(this.templateChunk);
        if (!container?.isValid) {
            return [];
        }

        return container.children.filter((child) => child?.isValid);
    }

    public getBackgroundScrollTargets() {
        const container = this.resolveBackgroundContainer(this.templateChunk);
        if (!container?.isValid) {
            return [];
        }

        return container.children.filter((child) => child?.isValid);
    }

    update() {
        this.ensureForwardBackgroundChunks();
        this.ensureForwardChunks();
        this.ensureForwardFeatureChunks();
        this.cleanupFarLeftChunks();
        this.cleanupFarLeftBackgroundChunks();
        this.cleanupFarLeftFeatureChunks();
    }

    private initializeChunks() {
        const sharedInitial = !!(
            this.initialChunk
            && this.initialBackgroundChunk
            && this.initialChunk === this.initialBackgroundChunk
        );

        if (this.initialBackgroundChunk?.isValid) {
            const parent = this.resolveBackgroundContainer(this.initialBackgroundChunk);
            if (parent) {
                this.reparentKeepingWorldPosition(this.initialBackgroundChunk, parent);
            }

            this.registerBackgroundChunk(this.initialBackgroundChunk);
            this.spawnedBackgroundChunkCount = 1;
        }

        if (!sharedInitial && this.initialChunk?.isValid) {
            const parent = this.resolveGameplayContainer(this.initialChunk);
            if (parent) {
                this.reparentKeepingWorldPosition(this.initialChunk, parent);
            }

            this.templateChunk = this.initialChunk;
            this.registerGameplayChunk(this.initialChunk);
            this.spawnedChunkCount = 1;
            return;
        }

        // Scene often points Initial Chunk + Initial Background at the same LevelChunk_Back.
        // Keep it as background and seed the first gameplay chunk beside it.
        this.seedFirstGameplayChunk(this.initialBackgroundChunk);
    }

    private seedFirstGameplayChunk(alignTo: Node | null) {
        const itemPrefab = this.getValidWeightedChunks(this.itemCategory.chunks)[0]?.prefab ?? null;
        const useTutorial = TutorialController.isJumpTutorialEnabledForRun() && !!this.tutorialChunks[0];
        const source = (useTutorial ? this.tutorialChunks[0] : null)
            ?? itemPrefab
            ?? this.fallbackChunkPrefab
            ?? null;
        if (!source) {
            console.warn('[LevelGenerator] No prefab to seed first gameplay chunk.');
            return;
        }

        const chunk = instantiate(source);
        chunk.name = this.makeSpawnedChunkName(chunk.name);

        const parent = this.resolveGameplayContainer(alignTo);
        if (!parent) {
            chunk.destroy();
            return;
        }

        parent.addChild(chunk);
        if (alignTo?.isValid) {
            chunk.setWorldPosition(alignTo.getWorldPosition(new Vec3()));
        }

        this.templateChunk = chunk;
        this.registerGameplayChunk(chunk);
        this.spawnedChunkCount = 1;
    }

    private ensureForwardChunks() {
        const chunks = this.getChunksSorted();
        if (chunks.length === 0) return;

        const spawnHorizonWorldX = this.getSpawnHorizonWorldX();
        let lastChunk = chunks[chunks.length - 1];
        let safety = 0;

        while (this.getWorldRightEdge(lastChunk) < spawnHorizonWorldX) {
            const nextChunk = this.spawnNextChunk(lastChunk);
            if (nextChunk === lastChunk) {
                break;
            }

            lastChunk = nextChunk;
            safety += 1;
            if (safety >= 32) {
                console.warn('[LevelGenerator] Reached forward chunk spawn safety limit.');
                break;
            }
        }
    }

    private ensureForwardBackgroundChunks() {
        if (this.backgroundChunks.length === 0) return;

        let backgroundChunks = this.getBackgroundChunksSorted();
        if (backgroundChunks.length === 0) {
            const firstBackgroundChunk = this.spawnInitialBackgroundChunk();
            if (!firstBackgroundChunk) return;

            backgroundChunks = [firstBackgroundChunk];
        }

        const spawnHorizonWorldX = this.getSpawnHorizonWorldX();
        let lastChunk = backgroundChunks[backgroundChunks.length - 1];
        let safety = 0;

        while (this.getWorldRightEdge(lastChunk) < spawnHorizonWorldX) {
            const nextChunk = this.spawnNextBackgroundChunk(lastChunk);
            if (nextChunk === lastChunk) {
                break;
            }

            lastChunk = nextChunk;
            safety += 1;
            if (safety >= 32) {
                console.warn('[LevelGenerator] Reached forward background spawn safety limit.');
                break;
            }
        }
    }

    private cleanupFarLeftChunks() {
        const chunks = this.getChunksSorted();
        if (chunks.length <= 1) return;

        const despawnWorldX = this.getDespawnHorizonWorldX();

        for (const chunk of chunks) {
            if (!chunk || !chunk.isValid) continue;

            if (this.getWorldRightEdge(chunk) < despawnWorldX) {
                chunk.destroy();
            }
        }

        this.activeGameplayChunks = this.activeGameplayChunks.filter((chunk) => chunk && chunk.isValid);
    }

    private cleanupFarLeftBackgroundChunks() {
        const chunks = this.getBackgroundChunksSorted();
        if (chunks.length <= 1) return;

        const despawnWorldX = this.getDespawnHorizonWorldX();

        for (const chunk of chunks) {
            if (!chunk || !chunk.isValid) continue;

            if (this.getWorldRightEdge(chunk) < despawnWorldX) {
                chunk.destroy();
            }
        }

        this.activeBackgroundChunks = this.activeBackgroundChunks.filter((chunk) => chunk && chunk.isValid);
    }

    private ensureForwardFeatureChunks() {
        const validChunks = this.getValidWeightedChunks(this.featureChunks);
        if (validChunks.length === 0) {
            if (!this.featureLaneEmptyWarned) {
                this.featureLaneEmptyWarned = true;
                console.warn('[LevelGenerator] Feature Chunks empty — assign LevelChunk_1Pit (etc.) in Parallel Features.');
            }
            return;
        }

        if (!this.featureLaneInitialized) {
            this.initializeFeatureLaneCursor();
        }

        const spawnHorizonWorldX = this.getSpawnHorizonWorldX();
        let safety = 0;

        while (this.nextFeatureSpawnX < spawnHorizonWorldX) {
            const candidates = this.getFeatureLaneCandidates();
            if (candidates.length === 0) {
                break;
            }

            const prefab = this.pickWeightedPrefab(candidates);
            if (!prefab) {
                break;
            }

            const spawned = this.spawnFeatureChunk(prefab, this.nextFeatureSpawnX);
            if (!spawned) {
                break;
            }

            this.lastFeaturePrefab = prefab;
            this.nextFeatureSpawnX = this.getWorldRightEdge(spawned, false) + this.rollFeatureGap();
            safety += 1;
            if (safety >= 32) {
                console.warn('[LevelGenerator] Reached forward feature spawn safety limit.');
                break;
            }
        }
    }

    private cleanupFarLeftFeatureChunks() {
        const chunks = this.getFeatureChunksSorted();
        if (chunks.length === 0) {
            return;
        }

        const despawnWorldX = this.getDespawnHorizonWorldX();

        for (const chunk of chunks) {
            if (!chunk || !chunk.isValid) continue;

            if (this.getWorldRightEdge(chunk, false) < despawnWorldX) {
                chunk.destroy();
            }
        }

        this.activeFeatureChunks = this.activeFeatureChunks.filter((chunk) => chunk && chunk.isValid);
    }

    private initializeFeatureLaneCursor() {
        // From the visible right edge + delay — independent of already-filled gameplay horizon.
        const delay = Math.max(0, this.featureFirstSpawnDelay);
        this.nextFeatureSpawnX = this.getCameraWorldX() + this.getCameraHalfWidth() + delay;
        this.featureLaneInitialized = true;
        console.log(
            `[LevelGenerator] Feature lane ready: ${this.getValidWeightedChunks(this.featureChunks).length} chunk(s), `
            + `first at x≈${this.nextFeatureSpawnX.toFixed(0)}`,
        );
    }

    private getFeatureLaneCandidates() {
        let entries = this.getValidWeightedChunks(this.featureChunks);
        if (
            this.featureAvoidSameInARow
            && this.lastFeaturePrefab
            && entries.length > 1
        ) {
            const filtered = entries.filter((entry) => entry.prefab !== this.lastFeaturePrefab);
            if (filtered.length > 0) {
                entries = filtered;
            }
        }

        return entries;
    }

    private rollFeatureGap() {
        const minGap = Math.max(0, this.featureMinGap);
        const maxGap = Math.max(minGap, this.featureMaxGap);
        if (maxGap <= minGap) {
            return minGap;
        }

        return minGap + Math.random() * (maxGap - minGap);
    }

    private spawnFeatureChunk(prefab: Prefab, leftEdgeWorldX: number) {
        const chunk = instantiate(prefab);
        chunk.name = `Feature_${chunk.name}_${this.nextFeatureCloneIndex++}`;

        const referenceChunk = this.getChunksSorted()[0] ?? this.initialChunk ?? this.templateChunk;
        const parent = this.resolveFeatureContainer(referenceChunk);
        if (!parent) {
            chunk.destroy();
            return null;
        }

        parent.addChild(chunk);
        // Draw above overlapping gameplay chunks so pit visuals aren't buried under ground sprites.
        chunk.setSiblingIndex(parent.children.length - 1);

        const width = Math.max(1, this.getChunkWidth(chunk, false));
        const worldPosition = referenceChunk?.getWorldPosition(new Vec3()) ?? new Vec3();
        worldPosition.x = leftEdgeWorldX + width * 0.5;
        chunk.setWorldPosition(worldPosition);

        this.registerFeatureChunk(chunk);
        if (this.nextFeatureCloneIndex <= 2) {
            console.log(`[LevelGenerator] Spawned feature "${chunk.name}" at x=${worldPosition.x.toFixed(0)}`);
        }
        return chunk;
    }

    private spawnNextChunk(previousChunk: Node) {
        const source = this.getNextChunkSource();
        if (!source) {
            return previousChunk;
        }

        const nextChunk = instantiate(source);
        nextChunk.name = this.makeSpawnedChunkName(nextChunk.name);

        const parent = this.resolveGameplayContainer(previousChunk);
        if (!parent) {
            nextChunk.destroy();
            return previousChunk;
        }

        parent.addChild(nextChunk);
        nextChunk.setSiblingIndex(previousChunk.getSiblingIndex() + 1);

        const previousWorldRight = this.getWorldRightEdge(previousChunk);
        const nextWidth = Math.max(1, this.getChunkWidth(nextChunk));
        const nextWorldPosition = previousChunk.getWorldPosition(new Vec3());
        nextWorldPosition.x = previousWorldRight + nextWidth * 0.5;
        nextChunk.setWorldPosition(nextWorldPosition);

        this.registerGameplayChunk(nextChunk);
        this.spawnedChunkCount++;
        this.warnIfChunkLooksUnscrollable(nextChunk);
        return nextChunk;
    }

    private spawnInitialBackgroundChunk() {
        const source = this.getNextBackgroundChunkSource();
        if (!source) return null;

        const chunk = instantiate(source);
        chunk.name = this.makeSpawnedBackgroundChunkName(chunk.name);

        const referenceChunk = this.getChunksSorted()[0] ?? this.initialChunk ?? this.templateChunk;
        const parent = this.resolveBackgroundContainer(referenceChunk);
        if (!parent) {
            chunk.destroy();
            return null;
        }

        parent.addChild(chunk);
        this.placeBackgroundBehindGameplay(chunk, referenceChunk);

        if (referenceChunk) {
            chunk.setPosition(referenceChunk.position.x, referenceChunk.position.y, referenceChunk.position.z);
        }

        this.registerBackgroundChunk(chunk);
        this.spawnedBackgroundChunkCount++;
        return chunk;
    }

    private spawnNextBackgroundChunk(previousChunk: Node) {
        const source = this.getNextBackgroundChunkSource();
        if (!source) {
            return previousChunk;
        }

        const nextChunk = instantiate(source);
        nextChunk.name = this.makeSpawnedBackgroundChunkName(nextChunk.name);

        const parent = this.resolveBackgroundContainer(previousChunk);
        if (!parent) {
            nextChunk.destroy();
            return previousChunk;
        }

        parent.addChild(nextChunk);
        nextChunk.setSiblingIndex(previousChunk.getSiblingIndex() + 1);

        const previousWorldRight = this.getWorldRightEdge(previousChunk);
        const nextWidth = Math.max(1, this.getChunkWidth(nextChunk));
        const nextWorldPosition = previousChunk.getWorldPosition(new Vec3());
        nextWorldPosition.x = previousWorldRight + nextWidth * 0.5;
        nextChunk.setWorldPosition(nextWorldPosition);

        this.registerBackgroundChunk(nextChunk);
        this.spawnedBackgroundChunkCount++;
        return nextChunk;
    }

    private getNextChunkSource(): Prefab | Node | null {
        return this.getChunkSourceByIndex(this.spawnedChunkCount);
    }

    private getNextBackgroundChunkSource(): Prefab | null {
        if (this.backgroundChunks.length === 0) return null;

        const source = this.backgroundChunks[this.spawnedBackgroundChunkCount % this.backgroundChunks.length];
        return source ?? null;
    }

    private getChunkSourceByIndex(index: number): Prefab | Node | null {
        const hasTutorial = TutorialController.isJumpTutorialEnabledForRun();
        // index 0 is the initial chunk already in the scene; spawned chunks start at 1.
        const spawnIndex = index - 1;

        if (hasTutorial && spawnIndex < this.tutorialChunks.length) {
            return this.tutorialChunks[spawnIndex];
        }

        const tutorialOffset = hasTutorial ? this.tutorialChunks.length : 0;
        const mandatoryIndex = spawnIndex - tutorialOffset;
        if (mandatoryIndex >= 0 && mandatoryIndex < this.mandatoryChunks.length) {
            return this.mandatoryChunks[mandatoryIndex];
        }

        const endlessPrefab = this.pickEndlessChunkPrefab();
        if (endlessPrefab) {
            return endlessPrefab;
        }

        if (this.fallbackChunkPrefab) {
            return this.fallbackChunkPrefab;
        }

        return this.templateChunk;
    }

    private pickEndlessChunkPrefab() {
        const candidatesByCategory = this.buildCategoryCandidates();
        const eligible = ENDLESS_CATEGORY_IDS.filter((id) => candidatesByCategory[id].length > 0);
        if (eligible.length === 0) {
            return null;
        }

        const pityForced = this.resolvePityCategory(eligible);
        const category = pityForced ?? this.pickWeightedCategory(
            eligible.map((id) => ({
                category: id,
                weight: Math.max(0, this.getCategoryConfig(id).weight),
            })),
        );

        const prefab = this.pickWeightedPrefab(candidatesByCategory[category]);
        if (!prefab) {
            return null;
        }

        this.recordEndlessPick(category, prefab);
        return prefab;
    }

    private buildCategoryCandidates(): Record<EndlessChunkCategoryId, WeightedChunk[]> {
        const result = {} as Record<EndlessChunkCategoryId, WeightedChunk[]>;
        for (const id of ENDLESS_CATEGORY_IDS) {
            result[id] = this.getCategoryCandidates(id);
        }
        return result;
    }

    private getCategoryConfig(id: EndlessChunkCategoryId): EndlessChunkCategoryConfig {
        switch (id) {
            case 'item':
                return this.itemCategory;
            case 'money':
                return this.moneyCategory;
            case 'huckster':
                return this.hucksterCategory;
            case 'seller':
                return this.sellerCategory;
        }
    }

    private getCategoryCandidates(id: EndlessChunkCategoryId) {
        const config = this.getCategoryConfig(id);
        if (Math.max(0, config.weight) <= 0) {
            return [];
        }

        const runtime = this.categoryRuntime[id];
        const minGap = Math.max(0, config.minGapChunks);
        if (minGap > 0 && runtime.chunksSinceLast < minGap) {
            return [];
        }

        let entries = this.getValidWeightedChunks(config.chunks);
        if (id === 'seller') {
            entries = entries.filter((entry) => {
                const offer = resolveSellerOfferFromPrefab(entry.prefab);
                if (!offer) {
                    return true;
                }
                return isSellerOfferAvailable(offer);
            });
        }

        if (config.avoidSameInARow && runtime.lastPrefab && entries.length > 1) {
            const filtered = entries.filter((entry) => entry.prefab !== runtime.lastPrefab);
            if (filtered.length > 0) {
                entries = filtered;
            }
        }

        return entries;
    }

    private resolvePityCategory(eligible: EndlessChunkCategoryId[]): EndlessChunkCategoryId | null {
        let best: EndlessChunkCategoryId | null = null;
        let bestSince = -1;

        for (const id of eligible) {
            const pityLimit = Math.max(0, this.getCategoryConfig(id).pityAfterChunks);
            if (pityLimit <= 0) {
                continue;
            }

            const since = this.categoryRuntime[id].chunksSinceLast;
            if (since < pityLimit) {
                continue;
            }

            if (since > bestSince) {
                bestSince = since;
                best = id;
            }
        }

        return best;
    }

    private pickWeightedCategory(
        entries: readonly { category: EndlessChunkCategoryId; weight: number }[],
    ): EndlessChunkCategoryId {
        const totalWeight = entries.reduce((sum, entry) => sum + entry.weight, 0);
        if (totalWeight <= 0) {
            return entries[entries.length - 1].category;
        }

        let roll = Math.random() * totalWeight;
        for (const entry of entries) {
            roll -= entry.weight;
            if (roll <= 0) {
                return entry.category;
            }
        }

        return entries[entries.length - 1].category;
    }

    private recordEndlessPick(category: EndlessChunkCategoryId, prefab: Prefab) {
        for (const id of ENDLESS_CATEGORY_IDS) {
            const runtime = this.categoryRuntime[id];
            if (id === category) {
                runtime.chunksSinceLast = 0;
                runtime.lastPrefab = prefab;
            } else {
                runtime.chunksSinceLast += 1;
            }
        }
    }

    private getValidWeightedChunks(entries: readonly WeightedChunk[]) {
        return entries.filter((entry) => entry && entry.prefab && entry.weight > 0);
    }

    private pickWeightedPrefab(entries: WeightedChunk[]) {
        const totalWeight = entries.reduce((sum, entry) => sum + entry.weight, 0);
        if (totalWeight <= 0) {
            return null;
        }

        let roll = Math.random() * totalWeight;

        for (const entry of entries) {
            roll -= entry.weight;
            if (roll <= 0) {
                return entry.prefab;
            }
        }

        return entries[entries.length - 1]?.prefab ?? null;
    }

    private makeSpawnedChunkName(baseName: string, suffixIndex?: number) {
        const suffix = suffixIndex ?? this.nextCloneIndex++;
        return `${baseName}_${suffix}`;
    }

    private makeSpawnedBackgroundChunkName(baseName: string) {
        return `${baseName}_${this.nextBackgroundCloneIndex++}`;
    }

    private getChunksSorted() {
        return this.getActiveChunksSorted(this.activeGameplayChunks);
    }

    private getBackgroundChunksSorted() {
        return this.getActiveChunksSorted(this.activeBackgroundChunks);
    }

    private getActiveChunksSorted(chunks: Node[]) {
        return chunks
            .filter((chunk) => chunk && chunk.isValid)
            .sort((a, b) => this.getWorldRightEdge(a) - this.getWorldRightEdge(b));
    }

    private registerGameplayChunk(chunk: Node) {
        if (!this.activeGameplayChunks.includes(chunk)) {
            this.activeGameplayChunks.push(chunk);
        }
    }

    private registerBackgroundChunk(chunk: Node) {
        if (!this.activeBackgroundChunks.includes(chunk)) {
            this.activeBackgroundChunks.push(chunk);
        }
    }

    private registerFeatureChunk(chunk: Node) {
        if (!this.activeFeatureChunks.includes(chunk)) {
            this.activeFeatureChunks.push(chunk);
        }
    }

    private getFeatureChunksSorted() {
        return this.getActiveChunksSorted(this.activeFeatureChunks);
    }

    private resolveGameplayContainer(referenceChunk: Node | null) {
        return this.gameplayContainer
            ?? referenceChunk?.parent
            ?? find('Canvas');
    }

    private resolveFeatureContainer(referenceChunk: Node | null) {
        return this.featureContainer
            ?? this.resolveGameplayContainer(referenceChunk);
    }

    private resolveBackgroundContainer(referenceChunk: Node | null) {
        return this.backgroundContainer
            ?? referenceChunk?.parent
            ?? find('Canvas');
    }

    private reparentKeepingWorldPosition(node: Node, parent: Node) {
        if (node.parent === parent) return;

        const worldPosition = node.getWorldPosition(new Vec3());
        node.setParent(parent);
        node.setWorldPosition(worldPosition);
    }

    private placeBackgroundBehindGameplay(backgroundChunk: Node, referenceChunk: Node | null) {
        if (!referenceChunk || backgroundChunk.parent !== referenceChunk.parent) return;

        backgroundChunk.setSiblingIndex(Math.max(0, referenceChunk.getSiblingIndex()));
    }

    private findGameplayChunkAtWorldX(worldX: number) {
        const chunks = this.getChunksSorted();
        if (chunks.length === 0) {
            return null;
        }

        for (const chunk of chunks) {
            const halfWidth = this.getChunkWidth(chunk) * 0.5;
            const centerX = chunk.worldPosition.x;
            if (worldX >= centerX - halfWidth && worldX <= centerX + halfWidth) {
                return chunk;
            }
        }

        let bestChunk = chunks[0];
        let bestDistance = Math.abs(bestChunk.worldPosition.x - worldX);
        for (let index = 1; index < chunks.length; index += 1) {
            const chunk = chunks[index];
            const distance = Math.abs(chunk.worldPosition.x - worldX);
            if (distance < bestDistance) {
                bestDistance = distance;
                bestChunk = chunk;
            }
        }

        return bestChunk;
    }

    private getChunkWidth(chunk: Node, enforceMinWidth = true) {
        const uiTransform = chunk.getComponent(UITransform);
        let measured = uiTransform?.contentSize.width ?? 0;

        if (measured <= 0) {
            for (const transform of chunk.getComponentsInChildren(UITransform)) {
                measured = Math.max(measured, transform.contentSize.width);
            }
        }

        if (measured <= 0) {
            measured = enforceMinWidth ? this.minChunkWidth : 1;
        }

        return enforceMinWidth ? Math.max(this.minChunkWidth, measured) : Math.max(1, measured);
    }

    private warnIfChunkLooksUnscrollable(chunk: Node) {
        if (chunk.name.startsWith('LevelChunk_')) {
            return;
        }

        console.warn(
            `[LevelGenerator] Chunk "${chunk.name}" is not named LevelChunk_*. `
            + 'Use a level-chunk prefab wrapper, not a raw Seller/Huckster prefab.',
        );
    }

    private getCameraWorldX() {
        const camera = this.getCameraNode();
        return camera?.worldPosition.x ?? 0;
    }

    private getSpawnHorizonWorldX() {
        return this.getCameraWorldX() + this.getCameraHalfWidth() + this.spawnAheadDistance;
    }

    private getDespawnHorizonWorldX() {
        return this.getCameraWorldX() - this.getCameraHalfWidth() - this.despawnBehindDistance;
    }

    private getWorldRightEdge(chunk: Node, enforceMinWidth = true) {
        return chunk.worldPosition.x + this.getChunkWidth(chunk, enforceMinWidth) * 0.5;
    }

    private getCameraNode() {
        if (this.cameraNode && this.cameraNode.isValid) {
            return this.cameraNode;
        }

        this.cameraNode = find('Canvas/Camera');
        return this.cameraNode;
    }

    private getCameraHalfWidth() {
        const canvas = find('Canvas');
        const canvasTransform = canvas?.getComponent(UITransform);
        return (canvasTransform?.contentSize.width ?? 1920) * 0.5;
    }
}

