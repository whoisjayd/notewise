# Data structures: Binary Search Tree

## Overview

How can a collection of records be searched quickly and still be changed cheaply? A sorted array searches fast but is slow to update, and a linked list is slow to search. A **binary search tree** (BST) is a structure that aims to do both well.[^1]

### After this chapter you can

- compare arrays, linked lists and binary search trees on search, insertion and removal;
- state the rule that makes a binary tree a binary search tree, and check it;
- search, insert and remove values, by hand and in code;
- explain why the shape of the tree decides its speed.

### Before you start

You should know arrays, linked lists, and what a node and a pointer are.

> **Background.** Big-O notation describes how work grows with the number of records *n*. O(1) means the work stays bounded however large the collection is; O(log n) means it grows by one step each time *n* doubles; O(n) means it grows in proportion to *n*.

## Why arrays and lists are not enough ([1:09](https://www.youtube.com/watch?v=pYT9F8_LFTM&t=69s))

What is wrong with the obvious structures for a collection that changes?

### Unsorted arrays and linked lists

Keep integers in the first cells of a large array and remember where the used part ends.

- **Search** compares cell after cell; in the worst case all *n* records are examined: O(n).
- **Insert** writes into the next free cell: O(1). When the array is full, a larger one (typically twice the size) is allocated and every record copied, which costs O(n) for that insertion.[^2]
- **Remove** must shift every later record one place left to close the gap: O(n).

A linked list keeps each record in a node that points to the next. Search still walks the list, O(n). Inserting at the head is O(1), while inserting at the tail of a list without a tail pointer is O(n). Removal is O(n), because the record must be found first.

### Why linear search is too slow ([4:51](https://www.youtube.com/watch?v=pYT9F8_LFTM&t=291s))

A machine making a million comparisons per second spends 10⁻⁶ s on each. With 100 million records a worst-case linear search takes 10⁸ × 10⁻⁶ s = **100 seconds**. Search is often the most frequent operation, so this is unusable.

### Binary search in a sorted array ([5:57](https://www.youtube.com/watch?v=pYT9F8_LFTM&t=357s))

If the array is **sorted**, each comparison can rule out half of what is left. Keep two indexes, `lo` and `hi`, around the cells that could still hold the target. Compare the target with the middle cell: if equal, stop; if smaller, discard the right half; otherwise discard the left half.

```python
def binary_search(items, target):
    lo, hi = 0, len(items) - 1
    while lo <= hi:
        mid = lo + (hi - lo) // 2
        if items[mid] == target:
            return mid
        if target < items[mid]:
            hi = mid - 1
        else:
            lo = mid + 1
    return None
```

Searching for 10 in `[8, 10, 12, 15, 17, 20, 25]` looks at 15 (10 is smaller, so keep `[8, 10, 12]`), then at 10: found in two comparisons.

The search space shrinks from *n* to *n*/2, *n*/4 and so on. After *k* halvings about *n*/2ᵏ records remain, and one remains when 2ᵏ = *n*, that is *k* = log₂ *n*. The exact worst case is at most ⌊log₂ n⌋ + 1 comparisons.[^3] For 100 million records that is 27 comparisons, about 27 microseconds instead of 100 seconds.

### The catch: keeping the array sorted ([6:56](https://www.youtube.com/watch?v=pYT9F8_LFTM&t=416s))

To insert a value such as 5, binary search finds the position in O(log n), but every larger record must then move right to make room: O(n). Removal shifts records the other way, also O(n). The method also needs an array, because it must reach the middle in one step.

### Check yourself

1. A sorted array holds a million records. Why is insertion slow although finding the position is fast?
2. Why does binary search not work well on a sorted linked list?
3. Roughly how many comparisons does binary search need for a thousand records?

**Answers**

1. Up to a million records must shift to open a cell.
2. Reaching the middle node takes a walk along the list, so halving saves no time.
3. At most ⌊log₂ 1000⌋ + 1 = 10.

## The binary search tree ([9:39](https://www.youtube.com/watch?v=pYT9F8_LFTM&t=579s))

How can halving be kept without shifting anything?

### The ordering rule

In a *binary tree* each node has at most two children, and each child is the root of its own *subtree*. A binary search tree adds one rule, for **every** node: all values in its left subtree are smaller than or equal to its value, and all values in its right subtree are greater.[^4]

```text
            15
          /    \
        10      20
       /  \    /  \
      8   12  17   25
```

Left of 15 are 10, 8 and 12, right of it 17, 20 and 25, and the same pattern holds at 10 and at 20. Change 12 to 16 and node 10 is still satisfied, since 16 is to its right, but the root is not: 16 would sit in the left subtree of 15. Checking each node only against its own two children is therefore not enough.

### Searching the tree ([14:08](https://www.youtube.com/watch?v=pYT9F8_LFTM&t=848s))

Start at the root. If the target equals the node's value, stop. If it is smaller, go to the left child, otherwise to the right child. Reaching an empty link means the value is absent.

```python
class Node:
    def __init__(self, key):
        self.key, self.left, self.right = key, None, None


def search(node, key):
    while node is not None:
        if key == node.key:
            return node
        node = node.left if key < node.key else node.right
    return None
```

Searching for 12: at 15, smaller, go left; at 10, larger, go right; at 12, found. At each step the ordering rule guarantees that the other subtree cannot contain the target, so it is discarded unread. The **height** of a tree is the number of links on its longest path from the root to a leaf, a node without children. A search visits at most height + 1 nodes, so it **costs time proportional to the height**.

### Check yourself

1. In the seven-value tree, which nodes are visited when searching for 17?
2. In that tree, could 9 be stored as the right child of 12?
3. Why may a whole subtree be skipped after one comparison?

**Answers**

1. 15, then 20, then 17.
2. No. Being right of 12, it would have to be greater than 12.
3. Every value in it lies on the wrong side of the value just compared.

## Shape decides speed ([15:54](https://www.youtube.com/watch?v=pYT9F8_LFTM&t=954s))

If cost is proportional to height, how tall can a tree of *n* values be?

### Balanced trees

A tree is **balanced** when, at every node, the heights of the left and right subtrees differ by at most 1. Then each step discards roughly half the remaining nodes (*n*, *n*/2, *n*/4, ...), so searching is a binary search: hence the name. The best case is the *perfect* tree, with every level full, like the seven-value tree above.

### The degenerate case

Inserting the same seven values in increasing order gives a chain:

```text
8
 \
  10
   \
    12
     \
      15 -> 17 -> 20 -> 25   (each the right child of the one before)
```

It obeys the ordering rule, but each step discards only one node. It behaves like a linked list: height 6 instead of 2, and search, insertion and removal degrade to O(n).

### What to expect in practice

The shape depends on the order of insertion. If keys arrive in random order, a search needs about 2 ln *n* comparisons on average, roughly 1.39 log₂ *n*.[^5] Sorted input, which is common, produces the worst case. *Self-balancing* trees, such as red–black and AVL trees, restructure themselves during updates to guarantee logarithmic height.[^6]

### Check yourself

1. You insert 1, 2, 3, 4, 5 into an empty BST. What is its height?
2. In a balanced tree of about a million values, roughly how many levels are there?
3. Two trees hold the same values. Can a search be faster in one than in the other?

**Answers**

1. 4: every value is the right child of the one before.
2. About 20, since 2²⁰ is just over a million.
3. Yes. The cost follows the height, which depends on the order in which the values were inserted.

## Changing the tree ([17:55](https://www.youtube.com/watch?v=pYT9F8_LFTM&t=1075s))

How can values be added and removed without breaking the ordering rule or shifting records?

### Inserting a value

Insertion walks the same path as search: go left if the new value is smaller than or equal to the node's value and right if it is greater, until the step would follow an empty link. The new node is attached there.

Inserting 19: 19 > 15, go right; 19 ≤ 20, go left; 19 > 17, and 17 has no right child, so 19 becomes it.

```text
            15
          /    \
        10      20
       /  \    /  \
      8   12  17   25
                \
                 19
```

```python
def insert(root, key):
    if root is None:
        return Node(key)
    if key <= root.key:
        root.left = insert(root.left, key)
    else:
        root.right = insert(root.right, key)
    return root
```

The function returns the root of the updated subtree, so `root = insert(root, 19)` also works on an empty tree.

### Why no record moves

Nothing has to move: making one link takes constant time, so insertion costs what the search for the position costs, O(log n) in a balanced tree.

### Removing a value ([18:50](https://www.youtube.com/watch?v=pYT9F8_LFTM&t=1130s))

Removal first finds the node, then relinks around it.[^7] There are three cases.

1. **No children:** drop the node.
2. **One child:** put that child in the node's place.
3. **Two children:** take the node's *predecessor*, the largest value in its left subtree (go left once, then right as far as possible), copy it into the node, and remove the predecessor from the left subtree. The predecessor has no right child, so that removal is case 1 or 2.[^8]

```python
def delete(root, key):
    if root is None:
        return None
    if key < root.key:
        root.left = delete(root.left, key)
    elif key > root.key:
        root.right = delete(root.right, key)
    elif root.left is None:
        return root.right
    elif root.right is None:
        return root.left
    else:
        predecessor = root.left
        while predecessor.right is not None:
            predecessor = predecessor.right
        root.key = predecessor.key
        root.left = delete(root.left, predecessor.key)
    return root
```

Removing 15 from the tree containing 19: its predecessor is 12, so the root becomes 12 and 10 keeps only its left child, 8. Every step follows one path downwards, so removal too costs time proportional to the height. Updates can unbalance a tree, which is why balanced variants repair the shape as part of each one.[^9]

### Check yourself

1. Where is 9 inserted in the seven-value tree?
2. Why is the predecessor a safe replacement for a removed node with two children?
3. Why is insertion into a BST cheaper than into a sorted array?

**Answers**

1. 9 ≤ 15, then 9 ≤ 10, then 9 > 8: it becomes the right child of 8.
2. Nothing else in the left subtree is larger than it, and everything in the right subtree is larger.
3. A new node is linked in; no other value moves.

## Summary

| Operation | Unsorted array | Linked list | Sorted array | BST, balanced | BST, worst |
|-|-|-|-|-|-|
| Search | O(n) | O(n) | O(log n) | O(log n) | O(n) |
| Insert | O(1) on average | O(1) at head | O(n) | O(log n) | O(n) |
| Remove | O(n) | O(n) | O(n) | O(log n) | O(n) |

A sorted array shows that order makes search fast but contiguous storage makes updates slow. A BST keeps the order in links instead, so one comparison still discards a whole part of the data and updates only relink nodes. All of this rests on the height staying small.

## Key terms

| Term | Meaning |
|-|-|
| Binary search | Searching sorted data by halving the search space |
| Binary tree | Nodes with at most two children each |
| Subtree | A node together with everything below it |
| Binary search tree | Binary tree with smaller or equal values left, greater values right, at every node |
| Leaf | A node without children |
| Height | Links on the longest path from the root to a leaf |
| Balanced tree | Subtree heights differ by at most 1 at every node |
| Predecessor | The largest value in a node's left subtree |

[^1]: These notes are based on the lecture *Data structures: Binary Search Tree*, <https://www.youtube.com/watch?v=pYT9F8_LFTM>. Sidebars marked Background and footnotes marked Supplementary go beyond it.
[^2]: Supplementary. Because the size doubles, such copies are rare: *n* appends cost time proportional to *n* in total, so an append is O(1) on average. R. Sedgewick and K. Wayne, *Algorithms*, 4th ed., §1.4, <https://algs4.cs.princeton.edu/14analysis/>
[^3]: Sedgewick and Wayne, *Algorithms*, 4th ed., §3.1, Proposition B, <https://algs4.cs.princeton.edu/31elementary/>
[^4]: Many texts, including Sedgewick and Wayne, §3.2, forbid equal keys altogether, <https://algs4.cs.princeton.edu/32bst/>. These notes place duplicates on the left, as the lecture does.
[^5]: Sedgewick and Wayne, *Algorithms*, 4th ed., §3.2, <https://algs4.cs.princeton.edu/32bst/>
[^6]: Supplementary. The lecture leaves balancing methods to later lessons.
[^7]: Supplementary. The lecture says only that removal adjusts links; the three cases follow Hibbard deletion, described with the successor by Sedgewick and Wayne, §3.2, <https://algs4.cs.princeton.edu/32bst/>
[^8]: Supplementary. With distinct keys the successor, the smallest value on the right, serves equally well. With duplicates kept on the left it does not: a second copy of the successor would remain on the right of its twin.
[^9]: Sedgewick and Wayne note that repeated random deletions of this kind tend to skew a tree, §3.2, <https://algs4.cs.princeton.edu/32bst/>
