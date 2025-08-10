#!/bin/python

import sys

from assembler import Compiler, Instruction

class Memory:
    def __init__(self):
        self.mem = dict()

    def __getitem__(self, key):
        if isinstance(key, (list, tuple)):
            for i in key:
                return self.mem[i]

        elif isinstance(key, slice):
            start = key.start if key.start is not None else 0
            stop = key.stop if key.stop is not None else max(self.mem.keys())

            return [ self[t] for t in range(start, stop + 1) ]

        else:
            if key in self.mem:
                return self.mem[key]
            else:
                return 0


    def __setitem__(self, key, value):
        if isinstance(value, (list, tuple, bytes)):
            for i in range(len(value)):
                self.mem[key + i] = value[i]
        else:
            self.mem[key] = value


# Treat all registers like they were in memory data, simpler to think about

def check_parity(a):
    parity = sum(map(int, bin(a)[2:])) % 2 == 0
    return 1 if parity else 0

class Processor:
    def __init__(self, origin=0x8000, memory=None):
        self.memory = Memory() if memory is None else memory
        self.instruction = Instruction()
        self.origin = origin
        self.reset(origin)

    # reset signal to restore state of processor
    def reset(self, origin=None):

        # Actually don't do this we need to have a better way of manupulating 
        # the register values, instead off just gung ho stuff
        self.regs = {
                "B" : 0, "C" : 0,
                "D" : 0, "E" : 0,
                "H" : 0, "L" : 0,
                "A" : 0, "F" : {'S' : 0, 'Z' : 0, 'A' : 0, 'P': 0, 'C': 0},
                "SP" : 0x7FFF,
                "IP" : 0
        }

        # get the lower from higher since they operate with higher
        self.doub_reg = {'B' : 'C', 'D' : 'E', 'H' : 'L'}

        self.halt = False
        if origin is None:
            self.regs['IP'] = self.origin
        else:
            self.regs['IP'] = origin

    # load the program to a particular location
    def load_program(self, data):
        self.memory[self.origin] = data
        self.regs['IP'] = self.origin

    def read_opcode(self):
        data = []

        data += [ self.memory[ self.regs['IP'] ] ]
        self.regs['IP'] += 1

        ins = self.instruction.ins[data[0]]

        size = ins['size'] - 1
        for i in range(size):
            data += [ self.memory[ self.regs['IP'] ] ]
            self.regs['IP'] += 1

        return data, ins

    # each instruction type
    def NOP(self, data, ins):
        pass

    def HLT(self, data, ins):
        self.halt = True

    def MOV(self, data, ins):
        src =  self.memory[(self.regs['H'] << 8) | self.regs['L']] if ins['args'][1] == 'M' else self.regs[ ins['args'][1] ]

        if ins['args'][0] == 'M':
            self.memory[(self.regs['H'] << 8) | self.regs['L']] = src
        else:
            self.regs[ ins['args'][0] ] = src

    def LXI(self, data, ins):
        if ins['args'][0] == 'SP':
            self.regs['SP'] = (data[2] << 8) | data[1]
        else:
            self.regs[ ins['args'][0] ] = data[2]
            self.regs[ self.doub_reg[ ins['args'][0] ] ] = data[1]

    def MVI(self, data, ins):
        self.regs[ ins['args'][0] ] = data[1]

    def XCHG(self, data, ins):
        self.regs['D'], self.regs['H'] = self.regs['H'], self.regs['D']
        self.regs['E'], self.regs['L'] = self.regs['L'], self.regs['E']

    def LDA(self, data, ins):
        self.regs['A'] = self.memory[ data[1] | (data[2] << 8) ]

    def STA(self, data, ins):
        self.memory[ data[1] | (data[2] << 8) ] = self.regs['A']


    def addition(self, arg, carry):
        out = self.regs['A'] + arg + carry

        su  = (out & 0xFF)
        cy  = (out & 0xFF00) != 0
        ac  = ((arg & 0xF) + (self.regs['A'] & 0xF)) & 0xF0 != 0

        self.regs['A'] = su
 
        self.regs['F']['S'] = 1 if (su & 0x80) != 0 else 0
        self.regs['F']['Z'] = 1 if su == 0 else 0
        self.regs['F']['C'] = 1 if cy else 0
        self.regs['F']['P'] = check_parity(self.regs['A'])
        self.regs['F']['A'] = 1 if ac else 0

    def subtraction(self, arg, borrow):
        self.addition((0xFF ^ arg) + 1, borrow)

    # Addition instruction
    def ADD(self, data, ins):
        if ins['args'][0] == 'M':
            arg = self.memory[ (self.regs['H'] << 8) | self.regs['L'] ]
        else:
            arg = self.regs[ ins['args'][0] ]
        self.addition(arg, 0)

    def ADC(self, data, ins):
        if ins['args'][0] == 'M':
            arg = self.memory[ (self.regs['H'] << 8) | self.regs['L'] ]
        else:
            arg = self.regs[ ins['args'][0] ]
        self.addition(arg, self.regs['F']['C'])

    def ADI(self, data, ins):
        arg = data[1]
        self.addition(arg, 0)

    def ACI(self, data, ins):
        arg = data[1]
        self.addition(arg, self.regs['F']['C'])

    # Subtraction instruction
    def SUB(self, data, ins):
        if ins['args'][0] == 'M':
            arg = self.memory[ (self.regs['H'] << 8) | self.regs['L'] ]
        else:
            arg = self.regs[ ins['args'][0] ]
        self.subtraction(arg, 0) 

    def SBB(self, data, ins):
        if ins['args'][0] == 'M':
            arg = self.memory[ (self.regs['H'] << 8) | self.regs['L'] ]
        else:
            arg = self.regs[ ins['args'][0] ]
        self.subtraction(arg, self.regs['F']['C']) 

    def SUI(self, data, ins):
        arg = data[1]
        self.subtraction(arg, 0) 

    def SBI(self, data, ins):
        arg = data[1]
        self.subtraction(arg, self.regs['F']['C']) 

    # increment decrement
    def INR(self, data, ins):
        self.regs[ ins['args'][0] ] += 1
        self.regs[ ins['args'][0] ] &= 0xFF

        self.regs['F']['S'] = 1 if self.regs[ ins['args'][0] ] & 0x80 != 0 else 0
        self.regs['F']['Z'] = 1 if self.regs[ ins['args'][0] ] == 0 else 0
        self.regs['F']['P'] = check_parity(self.regs[ ins['args'][0] ])

    def DCR(self, data, ins):
        self.regs[ ins['args'][0] ] -= 1
        self.regs[ ins['args'][0] ] &= 0xFF

        self.regs['F']['S'] = 1 if self.regs[ ins['args'][0] ] & 0x80 != 0 else 0
        self.regs['F']['Z'] = 1 if self.regs[ ins['args'][0] ] == 0 else 0
        self.regs['F']['P'] = check_parity(self.regs[ ins['args'][0] ])

    def INX(self, data, ins):
        num = (self.regs[ins['args'][0]] << 8) | self.regs[ self.doub_reg[ins['args'][0]] ]
        num += 1
        self.regs[ins['args'][0]] = (num & 0xFF00) >> 8
        self.regs[ self.doub_reg[ins['args'][0]]] = num & 0xFF

    def DCX(self, data, ins):
        num = (self.regs[ins['args'][0]] << 8) | self.regs[ self.doub_reg[ins['args'][0]] ]
        num -= 1
        self.regs[ins['args'][0]] = (num & 0xFF00) >> 8
        self.regs[ self.doub_reg[ins['args'][0]]] = num & 0xFF

    # logical operations

    def set_flag_after_logical(self):
        self.regs['F']['S'] = 1 if (self.regs['A'] & 0x80) != 0 else 0
        self.regs['F']['Z'] = 1 if self.regs['A'] == 0 else 0
        self.regs['F']['C'] = 0
        self.regs['F']['A'] = 0
        self.regs['F']['P'] = check_parity(self.regs['A'])

    def ANA(self, data, ins):
        if ins['args'][0] == 'M':
            arg = self.memory[ (self.regs['H'] << 8) | self.regs['L'] ]
        else:
            arg = self.regs[ ins['args'][0] ]
        self.regs['A'] &= arg
        self.set_flag_after_logical()

    def ORA(self, data, ins):
        if ins['args'][0] == 'M':
            arg = self.memory[ (self.regs['H'] << 8) | self.regs['L'] ]
        else:
            arg = self.regs[ ins['args'][0] ]
        self.regs['A'] |= arg
        self.set_flag_after_logical()

    def XRA(self, data, ins):
        if ins['args'][0] == 'M':
            arg = self.memory[ (self.regs['H'] << 8) | self.regs['L'] ]
        else:
            arg = self.regs[ ins['args'][0] ]
        self.regs['A'] ^= arg
        self.set_flag_after_logical()

    def ANI(self, data, ins):
        arg = data[1]
        self.regs['A'] &= arg
        self.set_flag_after_logical()

    def ORI(self, data, ins):
        arg = data[1]
        self.regs['A'] |= arg
        self.set_flag_after_logical()

    def XRI(self, data, ins):
        arg = data[1]
        self.regs['A'] ^= arg
        self.set_flag_after_logical()

    def CMA(self, data, ins):
        self.regs['A'] ^= 0xFF

    def compare(self, arg):
        acc = self.regs['A']

        self.regs['F']['Z'] = 1 if acc == arg else 0
        self.regs['F']['C'] = 1 if acc < arg else 0
        self.regs['F']['S'] = 1 if acc - arg < 0 else 0
        self.regs['F']['P'] = check_parity(self.regs['A'])
        self.regs['F']['A'] = 0     # i honestly could not care less

    def CMP(self, data, ins):
        if ins['args'][0] == 'M':
            arg = self.memory[ (self.regs['H'] << 8) | self.regs['L'] ]
        else:
            arg = self.regs[ ins['args'][0] ]
        self.compare(arg)

    def CPI(self, data, ins):
        self.compare(data[1])

    def JMP(self, data, ins):
        self.regs['IP'] = data[1] | (data[2] << 8)

    def JNZ(self, data, ins):
        if self.regs['F']['Z'] == 0:
            self.regs['IP'] = data[1] | (data[2] << 8)

    def JZ(self, data, ins):
        if self.regs['F']['Z'] == 1:
            self.regs['IP'] = data[1] | (data[2] << 8)

    def JNC(self, data, ins):
        if self.regs['F']['C'] == 0:
            self.regs['IP'] = data[1] | (data[2] << 8)

    def JC(self, data, ins):
        if self.regs['F']['C'] == 1:
            self.regs['IP'] = data[1] | (data[2] << 8)

    def JPO(self, data, ins):
        if self.regs['F']['P'] == 0:
            self.regs['IP'] = data[1] | (data[2] << 8)

    def JPE(self, data, ins):
        if self.regs['F']['P'] == 1:
            self.regs['IP'] = data[1] | (data[2] << 8)

    def JP(self, data, ins):
        if self.regs['F']['S'] == 0:
            self.regs['IP'] = data[1] | (data[2] << 8)

    def JM(self, data, ins):
        if self.regs['F']['S'] == 1:
            self.regs['IP'] = data[1] | (data[2] << 8)

    def step(self):
        if not self.halt:
            data, ins = self.read_opcode()
            self.__getattribute__(ins['opcode'])(data, ins)

            return  data, ins, self.regs
        else:
            print('Processor Halted')
            return None, None, None

    def exec(self):
        while not self.halt:
            self.step()
        print('E')


def main():
    if len(sys.argv) < 2:
        print(f'Usage: {sys.argv[0]} source.asm')
        exit(1)

    src = ''
    with open(sys.argv[1]) as f:
        src = f.read()

    com = Compiler(src)
    com.reset()
    program = com.assemble()

    proc = Processor()
    proc.load_program(program)

    print('Program loaded at address 0x8000\n')

    prop = ''
    while prop.lower() not in ['exit', 'quit']:
        prev = prop
        prop = input('> ')

        if prop == '':
            prop = prev

        if prop.strip() == 'help':
            print('Commands:')
            print('get  <start address> <end address>')
            print('set  <start address> <list of data>')
            print('step')
            print('exec')

        else:
            data = prop.strip().split()
            match data[0]:
                case 'get':
                    if(len(data) == 2):
                        addr = int(data[1], base=0)
                        data = proc.memory[addr]
                        print(f'{hex(addr)} : {data}')
                    else:
                        addr_start = int(data[1], base=0)
                        addr_end = int(data[2], base=0)
                        if addr_end > addr_start:
                            data = proc.memory[addr_start : addr_end]
                            print(f'{hex(addr_start)} : {data}')

                case 'set':
                    addr = int(data[1], base=0)
                    data = map(int, data[2:])
                    proc.memory[addr] = list(data)

                case 'step':
                    data, ins, regs = proc.step()
                    if data is not None:
                        print(ins['opcode'], ins['args'], data[1:], regs)

                case 'reset':
                    proc.reset()

                case 'exec':
                    proc.exec()
            print()


if __name__ == '__main__':
    main()
