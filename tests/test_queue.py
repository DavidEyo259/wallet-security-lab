"""Tests for the sweep priority queue (phase four)."""

from __future__ import annotations

from src.sweep.queue import PriorityQueue, SweepJob


class TestSweepJob:
    def test_job_stores_chain_address_and_priority(self):
        job = SweepJob(chain="ethereum", address="0xabc", priority=5)
        assert job.chain == "ethereum"
        assert job.address == "0xabc"
        assert job.priority == 5


class TestPriorityQueue:
    def test_pops_highest_priority_first(self):
        q = PriorityQueue()
        q.push(SweepJob("ethereum", "a", priority=1))
        q.push(SweepJob("ethereum", "b", priority=5))
        q.push(SweepJob("ethereum", "c", priority=3))
        assert q.pop().address == "b"
        assert q.pop().address == "c"
        assert q.pop().address == "a"

    def test_break_ties_by_insertion_order(self):
        q = PriorityQueue()
        q.push(SweepJob("ethereum", "first", priority=5))
        q.push(SweepJob("ethereum", "second", priority=5))
        assert q.pop().address == "first"
        assert q.pop().address == "second"

    def test_interrupt_promotes_job_to_head(self):
        q = PriorityQueue()
        q.push(SweepJob("ethereum", "low", priority=1))
        q.push(SweepJob("ethereum", "mid", priority=5))
        q.interrupt(SweepJob("ethereum", "urgent", priority=1))
        assert q.pop().address == "urgent"
        assert q.pop().address == "mid"
        assert q.pop().address == "low"

    def test_empty_queue_returns_none(self):
        q = PriorityQueue()
        assert q.pop() is None

    def test_len_and_is_empty(self):
        q = PriorityQueue()
        assert q.is_empty()
        assert len(q) == 0
        q.push(SweepJob("ethereum", "a", priority=1))
        assert not q.is_empty()
        assert len(q) == 1
        q.pop()
        assert q.is_empty()
