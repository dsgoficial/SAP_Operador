import smbc, os, sys

smb_file_path = sys.argv[1]
local_file_path = sys.argv[2]
# Credenciais pelo ambiente do processo (RasterLocal.buildSmbEnv), nunca pela
# linha de comando, que outros usuarios da maquina leem.
user = os.environ.get('SAP_SMB_USER', '')
passwd = os.environ.get('SAP_SMB_PASSWORD', '')
domain = os.environ.get('SAP_SMB_DOMAIN', '')


def do_auth (server, share, workgroup, username, password):
    return (domain, user, passwd)

ctx = smbc.Context() 
ctx.optionNoAutoAnonymousLogin = True
ctx.functionAuthData = do_auth
sfile = ctx.open(smb_file_path, os.O_RDONLY)
dfile = open(local_file_path, 'wb')
dfile.write(sfile.read())
sfile.close()
dfile.close()