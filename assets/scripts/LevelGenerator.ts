import { _decorator, Component, Node, Prefab, UITransform, Vec3, find, instantiate } from 'cc';
import { TutorialController } from './TutorialController';
import { isSellerOfferAvailable, resolveSellerOfferFromPrefab } from './Seller';

const { ccclass, property } = _decorator;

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
        tooltip: 'Чем больше вес, тем чаще этот чанк будет выпадать',
    })
    weight = 1;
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
        type: [WeightedChunk],
        displayName: 'Endless Chunks',
        tooltip: 'Список чанков для бесконечной части уровня с весами выпадения',
    })
    private endlessChunks: WeightedChunk[] = [];

    @property({
        displayName: 'Huckster Chunk Weight',
        tooltip: 'Общий вес появления любого чанка со скупщиком среди endless chunks',
    })
    private hucksterChunkWeight = 1;

    @property({
        type: [WeightedChunk],
        displayName: 'Huckster Chunks',
        tooltip: 'Конкретные чанки скупщиков. Их веса влияют только на выбор типа скупщика, когда выпал huckster chunk',
    })
    private hucksterChunks: WeightedChunk[] = [];

    @property({
        displayName: 'Seller Chunk Weight',
        tooltip: 'Общий вес появления любого чанка с продавцом апгрейдов среди endless chunks',
    })
    private sellerChunkWeight = 1;

    @property({
        type: [WeightedChunk],
        displayName: 'Seller Chunks',
        tooltip: 'Конкретные чанки продавцов. Их веса влияют только на выбор типа продавца, когда выпал seller chunk',
    })
    private sellerChunks: WeightedChunk[] = [];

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

    private templateChunk: Node | null = null;
    private cameraNode: Node | null = null;
    private spawnedChunkCount = 0;
    private nextCloneIndex = 1;
    private spawnedBackgroundChunkCount = 0;
    private nextBackgroundCloneIndex = 1;
    private activeGameplayChunks: Node[] = [];
    private activeBackgroundChunks: Node[] = [];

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
        this.cleanupFarLeftChunks();
        this.cleanupFarLeftBackgroundChunks();
    }

    private initializeChunks() {
        if (this.initialChunk && this.initialChunk.isValid) {
            const parent = this.resolveGameplayContainer(this.initialChunk);
            if (parent) {
                this.reparentKeepingWorldPosition(this.initialChunk, parent);
            }

            this.templateChunk = this.initialChunk;
            this.registerGameplayChunk(this.initialChunk);
            this.spawnedChunkCount = 1;
        }

        if (this.initialBackgroundChunk && this.initialBackgroundChunk.isValid) {
            const parent = this.resolveBackgroundContainer(this.initialChunk ?? this.templateChunk);
            if (parent) {
                this.reparentKeepingWorldPosition(this.initialBackgroundChunk, parent);
            }

            this.registerBackgroundChunk(this.initialBackgroundChunk);
            this.spawnedBackgroundChunkCount = 1;
        }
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
        const validEntries = this.getValidWeightedChunks(this.endlessChunks);
        const validHucksterEntries = this.getValidWeightedChunks(this.hucksterChunks);
        const validSellerEntries = this.getAvailableSellerChunks();
        const hucksterWeight = validHucksterEntries.length > 0 ? Math.max(0, this.hucksterChunkWeight) : 0;
        const sellerWeight = validSellerEntries.length > 0 ? Math.max(0, this.sellerChunkWeight) : 0;
        const endlessWeight = validEntries.reduce((sum, entry) => sum + entry.weight, 0);
        const totalWeight = endlessWeight + hucksterWeight + sellerWeight;

        if (totalWeight <= 0) {
            return null;
        }

        let roll = Math.random() * totalWeight;

        for (const entry of validEntries) {
            roll -= entry.weight;
            if (roll <= 0) {
                return entry.prefab;
            }
        }

        if (hucksterWeight > 0) {
            roll -= hucksterWeight;
            if (roll <= 0) {
                return this.pickWeightedPrefab(validHucksterEntries);
            }
        }

        if (sellerWeight > 0) {
            return this.pickWeightedPrefab(validSellerEntries);
        }

        return validEntries[validEntries.length - 1]?.prefab ?? null;
    }

    private getAvailableSellerChunks() {
        return this.getValidWeightedChunks(this.sellerChunks).filter((entry) => {
            const offer = resolveSellerOfferFromPrefab(entry.prefab);
            if (!offer) {
                return true;
            }

            return isSellerOfferAvailable(offer);
        });
    }

    private getValidWeightedChunks(entries: readonly WeightedChunk[]) {
        return entries.filter((entry) => entry && entry.prefab && entry.weight > 0);
    }

    private pickWeightedPrefab(entries: WeightedChunk[]) {
        const totalWeight = entries.reduce((sum, entry) => sum + entry.weight, 0);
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

    private resolveGameplayContainer(referenceChunk: Node | null) {
        return this.gameplayContainer
            ?? referenceChunk?.parent
            ?? find('Canvas');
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

    private getChunkWidth(chunk: Node) {
        const uiTransform = chunk.getComponent(UITransform);
        let measured = uiTransform?.contentSize.width ?? 0;

        if (measured <= 0) {
            for (const transform of chunk.getComponentsInChildren(UITransform)) {
                measured = Math.max(measured, transform.contentSize.width);
            }
        }

        if (measured <= 0) {
            measured = this.minChunkWidth;
        }

        return Math.max(this.minChunkWidth, measured);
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

    private getWorldRightEdge(chunk: Node) {
        return chunk.worldPosition.x + this.getChunkWidth(chunk) * 0.5;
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

