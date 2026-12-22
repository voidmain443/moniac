"""Vensim's functions whose names moniac has too, as the Vensim reader takes them.

moniac's equation parser knows Vensim's names with blanks (``VECTOR SELECT``), so a call
in a ``.mdl`` file would reach the model as moniac's function of that name. That is right
only where the rule of the specification gives the function Vensim's meaning and order of
arguments. :func:`vensim_call` decides for one call:

* ``DELAY CONVEYOR`` and ``QUEUE FIFO`` are not read. Vensim's functions of these names
  belong to its conveyor and queue variables and take other arguments than moniac's
  (FN-CONVEYOR-1, FN-QUEUE-1).
* ``VECTOR SELECT`` is read where its action is a number written in the call and its error
  action is a written 0. Vensim's actions 0 to 4 weight every selected value with its
  selection, so ``VECTOR SELECT(s, x, m, a, 0)`` becomes ``VECTOR_SELECT(s, s * x, m, a)``;
  its actions 6 to 10 are the same five without the weights, which are moniac's 0 to 4
  (FN-DIM-5). Action 5, an action computed during the run, and an error action other than
  0, with which Vensim stops the run, are not read.
* ``VECTOR SORT ORDER``, ``VECTOR RANK`` and ``ALLOCATE BY PRIORITY`` work along the last
  subscript of their first argument in Vensim; the reader marks it
  (:meth:`~moniac.io.vensim_arrays.Arrays.write`). ``ALLOCATE BY PRIORITY`` has Vensim's
  five arguments.
* The other functions have Vensim's meaning and order in the specification. A call is
  read with the number of arguments that Vensim's function takes; the seed, which moniac
  lets a model leave out, is always written in Vensim.

A call that is not read raises :class:`~moniac.io.vensim_arrays.Skip`: the variable is
left out, and the import report says which function and why.
"""

from __future__ import annotations

from .. import ir
from .vensim_arrays import Skip

#: Names that mean something else in Vensim than in moniac.
OTHER_MEANING = ("DELAY_CONVEYOR", "QUEUE_FIFO")
#: The number of arguments of Vensim's function, for the names that are read.
ARGUMENTS = {
    "ACTIVE_INITIAL": 2,
    "LOOKUP_FORWARD": 2,
    "LOOKUP_BACKWARD": 2,
    "LOOKUP_INVERT": 2,
    "LOOKUP_AREA": 3,
    "GET_DATA_AT_TIME": 2,
    "RANDOM_EXPONENTIAL": 5,
    "RANDOM_POISSON": 6,
    "RANDOM_GAMMA": 6,
    "RANDOM_BETA": 7,
    "RANDOM_BINOMIAL": 7,
    "RANDOM_WEIBULL": 6,
    "RANDOM_TRIANGULAR": 6,
    "VECTOR_SELECT": 5,
    "VECTOR_SORT_ORDER": 2,
    "VECTOR_RANK": 2,
    "ALLOCATE_BY_PRIORITY": 5,
}
#: Vensim's actions of VECTOR SELECT that weight the values with the selection, and
#: those that do not; both in moniac's order: sum, product, min, max, mean.
WEIGHTED = (0, 1, 2, 3, 4)
UNWEIGHTED = (6, 7, 8, 9, 10)


def shown(func: str) -> str:
    """The name as Vensim writes it: ``VECTOR SELECT``."""
    return func.upper().replace("_", " ")


def _written(node: ir.Expr) -> float | None:
    """The number that ``node`` writes, or None for anything computed."""
    if isinstance(node, ir.Number):
        return float(node.value)
    return None


def vensim_call(node: ir.Call) -> ir.Call:
    """``node``, a call of a ``.mdl`` file, as the call of moniac with Vensim's meaning."""
    func = node.func.upper()
    if func in OTHER_MEANING:
        raise Skip("function_other", text=shown(func))
    if func not in ARGUMENTS:
        return node
    if len(node.args) != ARGUMENTS[func]:
        raise Skip(
            "function_arguments",
            text=shown(func),
            count=str(len(node.args)),
            expected=str(ARGUMENTS[func]),
        )
    if func != "VECTOR_SELECT":
        return node
    selection, x, missing, action, error = node.args
    if _written(error) != 0:
        raise Skip("vector_select_error")
    number = _written(action)
    if number in WEIGHTED:
        assert number is not None
        x = ir.Binary("*", selection, x)
        return ir.Call(node.func, (selection, x, missing, ir.Number(int(number))), node.site)
    if number in UNWEIGHTED:
        assert number is not None
        index = UNWEIGHTED.index(int(number))
        return ir.Call(node.func, (selection, x, missing, ir.Number(index)), node.site)
    raise Skip("vector_select_action")
