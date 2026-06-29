import { Collider2D, Node, RigidBody2D, Sprite, SpriteFrame, UITransform, Vec3 } from 'cc';
import { Coin } from './Coin';

export function applySpritePreservingSize(
    sprite: Sprite,
    spriteFrame: SpriteFrame,
    transform?: UITransform | null,
) {
    const uiTransform = transform ?? sprite.node.getComponent(UITransform);
    const preservedSize = uiTransform?.contentSize.clone() ?? null;

    sprite.spriteFrame = spriteFrame;
    sprite.sizeMode = Sprite.SizeMode.CUSTOM;

    if (uiTransform && preservedSize) {
        uiTransform.setContentSize(preservedSize);
    }
}

export function captureNodeWorldScale(node: Node) {
    return node.worldScale.clone();
}

export function restoreNodeWorldScale(node: Node, worldScale: Vec3) {
    const parent = node.parent;
    if (!parent?.isValid) {
        node.setScale(worldScale);
        return;
    }

    const parentWorldScale = parent.worldScale;
    node.setScale(
        parentWorldScale.x !== 0 ? worldScale.x / parentWorldScale.x : worldScale.x,
        parentWorldScale.y !== 0 ? worldScale.y / parentWorldScale.y : worldScale.y,
        parentWorldScale.z !== 0 ? worldScale.z / parentWorldScale.z : worldScale.z,
    );
}

export function prepareMoneyPrefabForSpawn(
    root: Node,
    options?: { disableCoinLogic?: boolean; removePhysics?: boolean },
) {
    root.active = false;

    if (options?.removePhysics) {
        for (const rigidBody of [...root.getComponentsInChildren(RigidBody2D)]) {
            rigidBody.destroy();
        }

        for (const collider of [...root.getComponentsInChildren(Collider2D)]) {
            collider.destroy();
        }
    } else {
        for (const rigidBody of root.getComponentsInChildren(RigidBody2D)) {
            rigidBody.enabled = false;
        }

        for (const collider of root.getComponentsInChildren(Collider2D)) {
            collider.enabled = false;
        }
    }

    if (options?.disableCoinLogic !== false) {
        const coin = root.getComponent(Coin) ?? root.getComponentInChildren(Coin);
        if (coin) {
            coin.enabled = false;
        }
    }
}

export function activateSpawnedMoneyNode(root: Node) {
    if (root?.isValid) {
        root.active = true;
    }
}
