import maya.cmds as cmds  # type: ignore
import re

# Select parent options first, then select the child control last.
# Example:
#   Cog_CTRL, Transform_CTRL, World_CTRL, Child_CTRL

sels = cmds.ls(sl=True, long=False)

if len(sels) < 2:
    cmds.error("Select at least one parent control, then select the child control last.")

child_ctrl = sels[-1]
parent_ctrls = sels[:-1]

print("Parent options:", parent_ctrls)
print("Child control:", child_ctrl)

child_parent = cmds.listRelatives(child_ctrl, parent=True)

if not child_parent:
    cmds.error("{0} has no parent group. The child control should be under an offset/group.".format(child_ctrl))

child_ctrl_grp = child_parent[0]

follow_attr = "Follow"


def safe_name(name):
    """
    Maya node names cannot safely contain pipes, colons, spaces, etc.
    This makes a cleaner name for utility nodes.
    """
    return re.sub(r"[^a-zA-Z0-9_]", "_", name)


def get_short_name(node):
    """
    Makes enum labels cleaner if objects have long paths.
    """
    return node.split("|")[-1]


# ------------------------------------------------------------
# Create / update Follow enum
# ------------------------------------------------------------

enum_names = ":".join([get_short_name(parent) for parent in parent_ctrls])

if not cmds.attributeQuery(follow_attr, node=child_ctrl, exists=True):
    cmds.addAttr(
        child_ctrl,
        ln=follow_attr,
        at="enum",
        en=enum_names,
        keyable=True
    )
else:
    # If the attr already exists, update the enum list.
    cmds.addAttr(
        "{0}.{1}".format(child_ctrl, follow_attr),
        edit=True,
        en=enum_names
    )

cmds.setAttr("{0}.{1}".format(child_ctrl, follow_attr), 0)

# ------------------------------------------------------------
# Create constraints
# ------------------------------------------------------------

translate_constraint = cmds.parentConstraint(
    parent_ctrls,
    child_ctrl_grp,
    maintainOffset=True,
    skipRotate=["x", "y", "z"]
)[0]

rotate_constraint = cmds.parentConstraint(
    parent_ctrls,
    child_ctrl_grp,
    maintainOffset=True,
    skipTranslate=["x", "y", "z"]
)[0]

scale_constraint = cmds.scaleConstraint(
    parent_ctrls,
    child_ctrl_grp,
    maintainOffset=True
)[0]

# ------------------------------------------------------------
# Get weight aliases correctly per constraint type
# ------------------------------------------------------------

translate_weights = cmds.parentConstraint(
    translate_constraint,
    query=True,
    weightAliasList=True
)

rotate_weights = cmds.parentConstraint(
    rotate_constraint,
    query=True,
    weightAliasList=True
)

scale_weights = cmds.scaleConstraint(
    scale_constraint,
    query=True,
    weightAliasList=True
)

all_constraint_weights = [
    (translate_constraint, translate_weights),
    (rotate_constraint, rotate_weights),
    (scale_constraint, scale_weights)
]

# ------------------------------------------------------------
# Connect Follow enum to every constraint weight
# ------------------------------------------------------------

for constraint, weight_aliases in all_constraint_weights:
    for index, weight_alias in enumerate(weight_aliases):
        condition_node = cmds.createNode(
            "condition",
            name="{0}_{1}_{2}_{3}_COND".format(
                safe_name(child_ctrl),
                safe_name(follow_attr),
                safe_name(constraint),
                index
            )
        )

        # condition:
        # if child.Follow == index
        #     output = 1
        # else
        #     output = 0

        cmds.setAttr("{0}.operation".format(condition_node), 0)  # Equal
        cmds.setAttr("{0}.secondTerm".format(condition_node), index)

        cmds.setAttr("{0}.colorIfTrueR".format(condition_node), 1)
        cmds.setAttr("{0}.colorIfFalseR".format(condition_node), 0)

        cmds.connectAttr(
            "{0}.{1}".format(child_ctrl, follow_attr),
            "{0}.firstTerm".format(condition_node),
            force=True
        )

        cmds.connectAttr(
            "{0}.outColorR".format(condition_node),
            "{0}.{1}".format(constraint, weight_alias),
            force=True
        )

# Force the initial state to be clean:
# first parent = 1, every other parent = 0
cmds.setAttr("{0}.{1}".format(child_ctrl, follow_attr), 0)

print("Follow setup complete.")
print("Created enum:", "{0}.{1}".format(child_ctrl, follow_attr))
print("Translate constraint:", translate_constraint)
print("Rotate constraint:", rotate_constraint)
print("Scale constraint:", scale_constraint)