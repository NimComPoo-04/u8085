#!/bin/python

import re
import csv
import sys

# Loads instruction and gets information on them
class Instruction:
    def __init__(self, name='instructions.csv'):
        # We do not need to care about weird opcodes
        self.ins = [{'opcode': 'NOP', 'code': 0, 'size':1, 'args': []}] * 256
        with open(name) as file:
            reader = csv.reader(file)
            for row in reader:
                code = row[0]
                opcode = row[1]
                size = self.detect_size(row)
                ptr = int(code, base=16)
 
                if len(row) == 2:
                    self.ins[ptr] = {'opcode':opcode, 'code': code, 'size':size, 'args': []}
                elif len(row) == 3:
                    self.ins[ptr] = {'opcode':opcode, 'code': code, 'size':size, 'args': [ row[2] ]}
                elif len(row) == 4:
                    self.ins[ptr] = {'opcode':opcode, 'code': code, 'size':size, 'args': [ row[2], row[3] ]}

    def detect_size(self, l):
        for i in l:
            if i == 'd' or i == 'a':
                return 3
            if i == 'b':
                return 2
        return 1

    def detect_args_match(self, a, b):
        if len(a) != len(b):
            return False

        for t in zip(a, b):
            if t[0] != t[1] and t[0] not in ['b', 'a', 'd']:
                return False

        return True


    def __getitem__(self, key):
        if isinstance(key, (list, tuple)):
            gotvals = list(filter(lambda a: a['opcode'] == key[0], self.ins))
            for i in gotvals:
                if self.detect_args_match(i['args'], key[1:]):
                    co = i.copy()
                    co['args'] = [k[1] for k in filter(lambda t: t[0] in ['b', 'a', 'd'], zip(i['args'], key[1:]))]
                    return co
        return None


# NOTE: Find a better way to do this
def is_valid_number(a):
    try:
        k = int(a, base=0)
        return True
    except ValueError:
        return False


class Compiler:
    def __init__(self, source=''):
        self.source = source
        self.ins = Instruction()        # read all the relevant instructions
        self.reset()

    def reset(self, source = None):
        if source is not None:          # we can change the code aswell
            self.source = source
        self.size = 0                   # size of the whole program in binary
        self.tokens = []                # saves tokens
        self.labels = dict()            # stores offsets
        self.obj = []                   # object code that need to be kept
        self.bytes = []

    # compile all the code, requires perm addr
    def compile(self, origin=0x8000):
        self.bytes = []
        # substitute the labels
        for l in self.obj:
            for t in range(len(l['args'])):
                if is_valid_number(l['args'][t]):
                    l['args'][t] = int( l['args'][t], base=0 )

                elif l['args'][t] in self.labels:
                    l['args'][t] = self.labels[ l['args'][t] ] + origin

        # compile fr
        for l in self.obj:
            nums = []
            size = l['size']

            nums.append(int('0x'+l['code'], base=0))
            size -= 1

            if len(l['args']) != 0:
                nums += l['args'][0].to_bytes(length = size, byteorder = 'little')

            self.bytes += nums

        self.bytes = bytes(self.bytes)


    # compute all the label locations
    def compute_label_and_obj(self):
        self.labels = dict()            # stores offsets
        self.obj = []                   # object code that need to be kept
        newtokens = []

        offset = 0
        for tok in self.tokens:
            rest = tok
            while rest != [] and rest[0][-1] == ':':
                self.labels[ rest[0][:-1] ] = offset
                rest = rest[1:]
            if len(rest) != 0:
                inst = self.ins[ rest ]
                self.obj.append(inst)
                offset += inst['size']
            newtokens.append(rest)

        self.size = offset
        self.tokens = [t for t in newtokens if len(t) != 0]
        
    # parse all the tokens
    def parse_tokens(self):
        self.tokens = []                # saves tokens
        lines = self.source.splitlines()
        tokens = [re.split(r'(?:\s+)|(?:\s*,\s*)|(?:;.*$)', l) for l in lines]

        bruh = []
        for token in tokens:
            l = [t for t in token if t != '']
            if l == []:
                continue
            bruh.append(l)

        self.tokens = bruh

    def assemble(self, origin=0x8000, source=None):

        self.reset(source)
        self.parse_tokens()
        self.compute_label_and_obj()
        self.compile(origin)

        return self.bytes


def main():
    if len(sys.argv) < 2:
        print(f'Usage: {sys.argv[0]} source.asm')
        exit(1)

    src = ''
    with open(sys.argv[1]) as f:
        src = f.read()

    origin = 0x8000
    if len(sys.argv) >= 3:
        origin = int(sys.argv[2], base=0)

    com = Compiler(src)

    com.parse_tokens()
    com.compute_label_and_obj()
    com.compile(origin)

    print(com.tokens)
    print()
    print(com.labels)
    print()
    print(*com.obj, sep='\n')
    print()
    print(list(map(hex, com.bytes)))

if __name__ == '__main__':
    main()
