import { _decorator, Component, Node, Prefab, UITransform, find, instantiate } from 'cc';
import { TutorialController } from './TutorialController';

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
    @property({
        displayName: 'Chunk Prefix',
        tooltip: 'Только узлы с этим префиксом считаются чанками уровня',
    })
    private chunkNamePrefix = 'LevelChunk_';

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
        type: Prefab,
        displayName: 'Fallback Chunk Prefab',
        tooltip: 'Запасной префаб, если список чанков пока не заполнен',
    })
    private fallbackChunkPrefab: Prefab | null = null;

    private templateChunk: Node | null = null;
    private cameraNode: Node | null = null;
    private spawnedChunkCount = 0;
    private nextCloneIndex = 1;

    onLoad() {
        this.refreshTemplateChunk();
        this.replaceInitialChunk();
    }

    update() {
        this.refreshTemplateChunk();
        this.ensureForwardChunks();
        this.cleanupFarLeftChunks();
    }

    private refreshTemplateChunk() {
        if (this.templateChunk && this.templateChunk.isValid) {
            return;
        }

        const chunks = this.getChunksSorted();
        if (chunks.length === 0) return;

        this.templateChunk = chunks[0];
    }

    private replaceInitialChunk() {
        const currentChunks = this.getChunksSorted();
        const firstChunk = currentChunks[0];
        if (!firstChunk) return;

        const replacementSource = this.getChunkSourceByIndex(0);
        if (!replacementSource) {
            this.templateChunk = firstChunk;
            return;
        }

        const replacement = this.instantiateChunkSource(replacementSource);
        if (!replacement) {
            this.templateChunk = firstChunk;
            return;
        }

        const parent = firstChunk.parent;
        if (!parent) {
            replacement.destroy();
            this.templateChunk = firstChunk;
            return;
        }

        replacement.name = this.makeSpawnedChunkName(replacement.name, 0);
        parent.addChild(replacement);
        replacement.setSiblingIndex(firstChunk.getSiblingIndex());
        replacement.setPosition(firstChunk.position);

        firstChunk.destroy();
        this.templateChunk = replacement;
        this.spawnedChunkCount = 1;
    }

    private ensureForwardChunks() {
        const chunks = this.getChunksSorted();
        if (chunks.length === 0) return;

        const cameraRightEdge = this.getCameraRightEdge();
        let lastChunk = chunks[chunks.length - 1];

        while (this.getRightEdge(lastChunk) <= cameraRightEdge + this.spawnAheadDistance) {
            const nextChunk = this.spawnNextChunk(lastChunk);
            if (nextChunk === lastChunk) {
                break;
            }

            lastChunk = nextChunk;
        }
    }

    private cleanupFarLeftChunks() {
        const chunks = this.getChunksSorted();
        if (chunks.length <= 1) return;

        const cameraLeftEdge = this.getCameraLeftEdge();

        for (const chunk of chunks) {
            if (!chunk || !chunk.isValid) continue;

            if (this.getRightEdge(chunk) < cameraLeftEdge - this.despawnBehindDistance) {
                chunk.destroy();
            }
        }
    }

    private spawnNextChunk(previousChunk: Node) {
        const source = this.getNextChunkSource();
        if (!source) {
            return previousChunk;
        }

        const nextChunk = instantiate(source);
        nextChunk.name = this.makeSpawnedChunkName(nextChunk.name);

        const parent = previousChunk.parent;
        if (!parent) {
            return previousChunk;
        }

        parent.addChild(nextChunk);
        nextChunk.setSiblingIndex(previousChunk.getSiblingIndex() + 1);

        const previousRightEdge = this.getRightEdge(previousChunk);
        const nextWidth = this.getChunkWidth(nextChunk);
        const nextX = previousRightEdge + nextWidth * 0.5;
        nextChunk.setPosition(nextX, previousChunk.position.y, previousChunk.position.z);

        this.spawnedChunkCount++;
        return nextChunk;
    }

    private getNextChunkSource(): Prefab | Node | null {
        return this.getChunkSourceByIndex(this.spawnedChunkCount);
    }

    private getChunkSourceByIndex(index: number): Prefab | Node | null {
        const hasTutorial = TutorialController.isJumpTutorialEnabledForRun();

        if (hasTutorial && index < this.tutorialChunks.length) {
            return this.tutorialChunks[index];
        }

        const tutorialOffset = hasTutorial ? this.tutorialChunks.length : 0;
        const mandatoryIndex = index - tutorialOffset;
        if (mandatoryIndex < this.mandatoryChunks.length) {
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

    private instantiateChunkSource(source: Prefab | Node) {
        if (source instanceof Node) {
            return instantiate(source);
        }

        return instantiate(source);
    }

    private pickEndlessChunkPrefab() {
        const validEntries = this.endlessChunks.filter((entry) => entry && entry.prefab && entry.weight > 0);
        if (validEntries.length === 0) {
            return null;
        }

        const totalWeight = validEntries.reduce((sum, entry) => sum + entry.weight, 0);
        let roll = Math.random() * totalWeight;

        for (const entry of validEntries) {
            roll -= entry.weight;
            if (roll <= 0) {
                return entry.prefab;
            }
        }

        return validEntries[validEntries.length - 1].prefab;
    }

    private makeSpawnedChunkName(baseName: string, suffixIndex?: number) {
        const normalized = baseName.startsWith(this.chunkNamePrefix)
            ? baseName
            : `${this.chunkNamePrefix}${baseName}`;

        const suffix = suffixIndex ?? this.nextCloneIndex++;
        return `${normalized}_${suffix}`;
    }

    private getChunksSorted() {
        const canvas = find('Canvas');
        if (!canvas) return [];

        const chunks: Node[] = [];
        const visit = (node: Node) => {
            if (node.name.startsWith(this.chunkNamePrefix)) {
                chunks.push(node);
                return;
            }

            for (const child of node.children) {
                visit(child);
            }
        };

        visit(canvas);
        chunks.sort((a, b) => a.position.x - b.position.x);
        return chunks;
    }

    private getChunkWidth(chunk: Node) {
        const uiTransform = chunk.getComponent(UITransform);
        return uiTransform?.contentSize.width ?? 0;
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

    private getCameraRightEdge() {
        const camera = this.getCameraNode();
        if (!camera) return this.getCameraHalfWidth();

        return camera.position.x + this.getCameraHalfWidth();
    }

    private getCameraLeftEdge() {
        const camera = this.getCameraNode();
        if (!camera) return -this.getCameraHalfWidth();

        return camera.position.x - this.getCameraHalfWidth();
    }

    private getRightEdge(chunk: Node) {
        return chunk.position.x + this.getChunkWidth(chunk) * 0.5;
    }
}

