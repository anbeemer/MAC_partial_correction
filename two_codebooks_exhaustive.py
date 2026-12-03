#!/usr/bin/env python3

import argparse
import csv
import itertools
import time


def iter_bits(mask):
    while mask:
        bit = mask & -mask
        mask ^= bit
        yield bit.bit_length() - 1


def incompatible_order(x, y):
    return bool(x & ~y) and bool(y & ~x)


def direct_validity(a, b, n):
    for book in (a, b):
        if not book:
            return False
        for x, xp in itertools.combinations(book, 2):
            if not incompatible_order(x, xp):
                return False
    mask = (1 << n) - 1
    for x, xp in itertools.combinations(a, 2):
        plus, minus = x & ~xp & mask, xp & ~x & mask
        for y, yp in itertools.combinations(b, 2):
            up, down = y & ~yp & mask, yp & ~y & mask
            if not ((plus & up) or (minus & down)):
                return False
            if not ((plus & down) or (minus & up)):
                return False
    return True


def verify_all_attacks(a, b, n):
    received_to_pairs = {}
    clean_received = set()
    for x in a:
        for y in b:
            clean = tuple(((x >> i) & 1) + ((y >> i) & 1)
                          for i in range(n))
            clean_received.add(clean)
            for s in range(1 << n):
                r = tuple(clean[i] + ((s >> i) & 1) for i in range(n))
                received_to_pairs.setdefault(r, set()).add((x, y))
    for r, pairs in received_to_pairs.items():
        if len({x for x, y in pairs}) > 1 and len({y for x, y in pairs}) > 1:
            return False
        if r in clean_received and len(pairs) != 1:
            return False
    return True


class PlainExhaustive:
    def __init__(self, n):
        if n < 1:
            raise ValueError('n must be positive')
        self.n = n
        self.word_count = 1 << n
        self.all_words = (1 << self.word_count) - 1
        self.incomparable_masks = [
            sum(1 << v for v in range(self.word_count)
                if incompatible_order(w, v))
            for w in range(self.word_count)
        ]
        self.row_permutations = {}
        self.pair_check_cache = {}
        self.orbits_by_size = {}
        self.calls = 0

    def _row_maps(self, k):
        if k not in self.row_permutations:
            self.row_permutations[k] = [
                [sum(1 << pi[j] for j in range(k) if (p >> j) & 1)
                 for p in range(1 << k)]
                for pi in itertools.permutations(range(k))
            ]
        return self.row_permutations[k]

    def _first_book_key(self, book):
        k = len(book)
        columns = [
            sum(((word >> col) & 1) << j for j, word in enumerate(book))
            for col in range(self.n)
        ]
        return min(tuple(sorted(row[p] for p in columns))
                   for row in self._row_maps(k))

    def extend_first_books(self, previous):
        result = {}
        for book in previous.values():
            possible = self.all_words
            for word in book:
                possible &= self.incomparable_masks[word]
            for w in iter_bits(possible):
                new = tuple(sorted(book + (w,)))
                key = self._first_book_key(new)
                if key not in result:
                    result[key] = new
        return result

    def _allowed_second_pairs_for_first_pair(self, x, xp):
        p, m = x & ~xp, xp & ~x
        key = (min(p, m), max(p, m))
        if key in self.pair_check_cache:
            return self.pair_check_cache[key]

        result = [0] * self.word_count
        for y in range(self.word_count):
            for z in iter_bits(self.incomparable_masks[y]):
                up, down = y & ~z, z & ~y
                if ((up & p) or (down & m)) and \
                   ((up & m) or (down & p)):
                    result[y] |= 1 << z
        self.pair_check_cache[key] = result
        return result

    def second_pair_checks(self, first):
        ok = self.incomparable_masks.copy()
        for x, xp in itertools.combinations(first, 2):
            constraint = self._allowed_second_pairs_for_first_pair(x, xp)
            for y in range(self.word_count):
                ok[y] &= constraint[y]
        return ok

    def find_second_book(self, ok, target):
        if target < 1:
            return ()

        def rec(chosen, candidates):
            self.calls += 1
            if len(chosen) == target:
                return chosen
            if len(chosen) + candidates.bit_count() < target:
                return None
            while candidates:
                low = candidates & -candidates
                candidates ^= low
                word = low.bit_length() - 1
                remaining = candidates & ok[word]
                if len(chosen) + 1 + remaining.bit_count() >= target:
                    answer = rec(chosen + (word,), remaining)
                    if answer is not None:
                        return answer
            return None

        return rec((), self.all_words)

    def every_second_book(self, ok, target):
        def rec(chosen, candidates):
            if len(chosen) == target:
                yield chosen
                return
            if len(chosen) + candidates.bit_count() < target:
                return
            while candidates:
                low = candidates & -candidates
                candidates ^= low
                word = low.bit_length() - 1
                remaining = candidates & ok[word]
                if len(chosen) + 1 + remaining.bit_count() >= target:
                    yield from rec(chosen + (word,), remaining)

        yield from rec((), self.all_words)

    def optimum(self, balanced=False, verbose=True):
        previous = {(): ()}
        best = 0
        stopped_at = None
        for a in range(1, self.word_count + 1):
            current = self.extend_first_books(previous)
            self.orbits_by_size[a] = current
            if verbose:
                print(f'a={a}: {len(current)} first-codebook orbits',
                      flush=True)
            if not current:
                stopped_at = a
                break

            if balanced:
                available = any(
                    self.find_second_book(self.second_pair_checks(A), a)
                    is not None
                    for A in current.values()
                )
                if available:
                    best = a * a
                else:
                    stopped_at = a
                    break
            elif a == 1:
                largest = 1
                while self.find_second_book(self.incomparable_masks,
                                            largest + 1) is not None:
                    largest += 1
                best = largest
            else:
                available_balanced = False
                firsts = list(current.values())
                if a == 2:
                    # Search order only; it does NOT exclude any candidates.
                    firsts.sort(key=lambda A: (A[0] ^ A[1]).bit_count(),
                                reverse=True)
                for A in firsts:
                    ok = self.second_pair_checks(A)
                    required = max(a, best // a + 1)
                    found = self.find_second_book(ok, required)
                    if found is not None:
                        available_balanced = True
                        largest = required
                        while self.find_second_book(ok, largest + 1) \
                                is not None:
                            largest += 1
                        best = max(best, a * largest)
                    elif required > a and not available_balanced:
                        if self.find_second_book(ok, a) is not None:
                            available_balanced = True
                if not available_balanced:
                    stopped_at = a
                    break
            previous = current
        return best, stopped_at

    def all_optimal_representatives(self, product, balanced=False,
                                    independent=False, verify=False):
        n = self.n
        maps = []
        for pi in itertools.permutations(range(n)):
            maps.append([
                sum(1 << pi[i] for i in range(n) if (w >> i) & 1)
                for w in range(self.word_count)
            ])

        def canonical_pair(a, b):
            if independent:
                ca = min(tuple(sorted(p[w] for w in a)) for p in maps)
                cb = min(tuple(sorted(p[w] for w in b)) for p in maps)
                return min((ca, cb), (cb, ca))
            result = None
            for p in maps:
                ca = tuple(sorted(p[w] for w in a))
                cb = tuple(sorted(p[w] for w in b))
                key = min((ca, cb), (cb, ca))
                if result is None or key < result:
                    result = key
            return result

        classes = {}
        raw_extensions = 0
        for a, firsts in self.orbits_by_size.items():
            if not firsts or product % a:
                continue
            b = product // a
            if b < a or (balanced and b != a):
                continue
            for A in firsts.values():
                ok = self.second_pair_checks(A)
                for B in self.every_second_book(ok, b):
                    raw_extensions += 1
                    if verify:
                        assert direct_validity(A, B, n), (A, B)
                    key = canonical_pair(A, B)
                    classes.setdefault(key, (A, B))
        representatives = sorted(classes if not independent else classes.values())
        if verify:
            for A, B in representatives:
                assert verify_all_attacks(A, B, n), (A, B)
        return representatives, raw_extensions


def save_csv(path, n, pairs):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['class', 'n', 'size_C1', 'size_C2', 'C1', 'C2'])
        for i, (a, b) in enumerate(pairs, 1):
            writer.writerow([
                i, n, len(a), len(b),
                ' '.join(format(x, f'0{n}b') for x in a),
                ' '.join(format(y, f'0{n}b') for y in b),
            ])


def run(n, balanced=False, independent=False, verify=False, verbose=True):
    t0 = time.perf_counter()
    solver = PlainExhaustive(n)
    optimum, stop = solver.optimum(balanced=balanced, verbose=verbose)
    pairs, extensions = solver.all_optimal_representatives(
        optimum, balanced=balanced, independent=independent, verify=verify
    )
    if verbose:
        print(f'\nn={n}: optimal product={optimum}, '
              f'optimal classes={len(pairs)}')
        print(f'first size ruled out by exhaustive (a,a) test: {stop}')
        print(f'optimal second-book extensions: {extensions}')
        print(f'elapsed: {time.perf_counter()-t0:.2f}s')
    return optimum, pairs


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument('--n', type=int)
    parser.add_argument('--output', type=str)
    parser.add_argument('--balanced', action='store_true',
                        help='require |C1|=|C2|')
    parser.add_argument('--independent', action='store_true',
                        help='independent coordinate permutations for the two books')
    parser.add_argument('--verify', action='store_true',
                        help='directly verify all attack vectors for every class')
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()

    if args.self_test:
        expected = {1: (1, 3), 2: (2, 3), 3: (4, 3),
                    4: (8, 1), 5: (12, 16), 6: (24, 1)}
        for n, want in expected.items():
            opt, pairs = run(n, verify=True, verbose=False)
            print(f'n={n}: optimal product={opt}, classes={len(pairs)}')
            assert (opt, len(pairs)) == want
        opt, pairs = run(5, balanced=True, verify=True, verbose=False)
        assert (opt, len(pairs)) == (9, 3)
        print('All self-tests passed.')
        return

    if args.n is None or args.n < 1:
        parser.error('provide --n with a positive integer')
    optimum, reps = run(args.n, balanced=args.balanced,
                        independent=args.independent, verify=args.verify)
    if args.output:
        save_csv(args.output, args.n, reps)
        print(f'Saved {len(reps)} classes to {args.output}')
    else:
        for i, (a, b) in enumerate(reps, 1):
            print(f'Class {i}:')
            print('  C1 = {' + ', '.join(format(w, f'0{args.n}b')
                                       for w in a) + '}')
            print('  C2 = {' + ', '.join(format(w, f'0{args.n}b')
                                       for w in b) + '}')


if __name__ == '__main__':
    main()
