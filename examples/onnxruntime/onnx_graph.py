"""Build an ONNX model in memory, without the `onnx` package, which the worker image does not have.

`onnxruntime` reads a model as a protobuf message, and `protobuf` is in the image because `onnxruntime` needs it.
So this module declares the few ONNX messages a small network uses, with the field names and numbers of the public
schema, https://github.com/onnx/onnx/blob/main/onnx/onnx.proto, and `protobuf` writes the bytes.
"""

import numpy as np
from google.protobuf import descriptor_pb2, descriptor_pool, message_factory

# message: {field: (number, type)}. A type that ends in * is a repeated field.
SCHEMA = {
    "Model": {"ir_version": (1, "int64"), "graph": (7, "Graph"), "opset_import": (8, "Opset*")},
    "Opset": {"domain": (1, "string"), "version": (2, "int64")},
    "Graph": {"node": (1, "Node*"), "name": (2, "string"), "initializer": (5, "Tensor*"),
              "input": (11, "ValueInfo*"), "output": (12, "ValueInfo*")},
    "Node": {"input": (1, "string*"), "output": (2, "string*"), "name": (3, "string"), "op_type": (4, "string")},
    "Tensor": {"dims": (1, "int64*"), "data_type": (2, "int32"), "name": (8, "string"), "raw_data": (9, "bytes")},
    "ValueInfo": {"name": (1, "string"), "type": (2, "Type")},
    "Type": {"tensor_type": (1, "TensorType")},
    "TensorType": {"elem_type": (1, "int32"), "shape": (2, "Shape")},
    "Shape": {"dim": (1, "Dim*")},
    "Dim": {"dim_value": (1, "int64"), "dim_param": (2, "string")},
}
FLOAT = 1  # TensorProto.DataType
OPSET, IR_VERSION = 17, 8


def _messages():
    field = descriptor_pb2.FieldDescriptorProto
    file = descriptor_pb2.FileDescriptorProto(name="mini_onnx.proto", package="mini_onnx")
    for name, fields in SCHEMA.items():
        message = file.message_type.add(name=name)
        for key, (number, kind) in fields.items():
            base = kind.rstrip("*")
            f = message.field.add(name=key, number=number,
                                  label=field.LABEL_REPEATED if kind.endswith("*") else field.LABEL_OPTIONAL)
            if base in SCHEMA:
                f.type, f.type_name = field.TYPE_MESSAGE, f".mini_onnx.{base}"
            else:
                f.type = getattr(field, f"TYPE_{base.upper()}")
    pool = descriptor_pool.DescriptorPool()
    pool.Add(file)
    return {n: message_factory.GetMessageClass(pool.FindMessageTypeByName(f"mini_onnx.{n}")) for n in SCHEMA}


ONNX = _messages()


def model(nodes, weights, inputs, outputs):
    """The bytes of a float32 network.

    nodes: (op_type, input names, output name) in order. weights: {name: array}. inputs and outputs: {name: shape},
    where a string in a shape is a dimension that may vary, such as the number of shots."""
    def info(name, shape):
        dims = [{"dim_param": d} if isinstance(d, str) else {"dim_value": d} for d in shape]
        return {"name": name, "type": {"tensor_type": {"elem_type": FLOAT, "shape": {"dim": dims}}}}

    graph = {
        "name": "network",
        "node": [{"op_type": op, "input": ins, "output": [out]} for op, ins, out in nodes],
        "initializer": [{"name": n, "dims": w.shape, "data_type": FLOAT, "raw_data": np.asarray(w, "<f4").tobytes()}
                        for n, w in weights.items()],
        "input": [info(*i) for i in inputs.items()],
        "output": [info(*o) for o in outputs.items()],
    }
    return ONNX["Model"](ir_version=IR_VERSION, opset_import=[{"version": OPSET}], graph=graph).SerializeToString()
